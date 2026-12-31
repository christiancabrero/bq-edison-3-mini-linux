// SPDX-License-Identifier: GPL-2.0
/*
 * OmniVision OV5648 5MP MIPI CSI-2 V4L2 Subdevice Driver for Intel AtomISP2400
 * Specifically tuned for Bay Trail 19.2 MHz XVCLK on bq Edison 3 Mini
 * (I2C3 @ 0x36, CsiPort=1, 2 lanes, GPO1:17 reset + GPO1:21 powerdown).
 */
#include <linux/acpi.h>
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/pm_runtime.h>
#include <media/v4l2-async.h>
#include <media/v4l2-ctrls.h>
#include <media/v4l2-device.h>
#include <media/v4l2-fwnode.h>
#include <media/v4l2-subdev.h>

#include "ov5648_regs_bq.h"

#define OV5648_REG_STREAM_CTRL   0x0100
#define OV5648_REG_SW_RESET      0x0103
#define OV5648_REG_CHIP_ID_H     0x300a
#define OV5648_REG_CHIP_ID_L     0x300b
#define OV5648_CHIP_ID           0x5648

#define OV5648_REG_EXPOSURE_H    0x3500
#define OV5648_REG_EXPOSURE_M    0x3501
#define OV5648_REG_EXPOSURE_L    0x3502
#define OV5648_REG_GAIN_H        0x350a
#define OV5648_REG_GAIN_L        0x350b
#define OV5648_REG_VTS_H         0x380e
#define OV5648_REG_VTS_L         0x380f

#define OV5648_NATIVE_WIDTH      2624
#define OV5648_NATIVE_HEIGHT     1956
#define OV5648_ACTIVE_WIDTH      2592
#define OV5648_ACTIVE_HEIGHT     1944
#define OV5648_PIXEL_RATE        84480000ULL

static const s64 ov5648_link_freqs[] = {
	211200000ULL,
};

struct ov5648_mode {
	u32 width;
	u32 height;
	u32 hts;
	u32 vts;
	const struct ov5648_regval *regs;
	size_t n_regs;
};

static const struct ov5648_mode ov5648_modes[] = {
	{
		.width  = 1304,
		.height = 976,
		.hts    = 2400,
		.vts    = 1024,
		.regs   = ov5648_1304x976,
		.n_regs = ARRAY_SIZE(ov5648_1304x976),
	},
	{
		.width  = 1296,
		.height = 736,
		.hts    = 2400,
		.vts    = 784,
		.regs   = ov5648_1296x736,
		.n_regs = ARRAY_SIZE(ov5648_1296x736),
	},
	{
		.width  = 2592,
		.height = 1944,
		.hts    = 2838,
		.vts    = 1984,
		.regs   = ov5648_2592x1944,
		.n_regs = ARRAY_SIZE(ov5648_2592x1944),
	},
};

struct ov5648_dev {
	struct i2c_client *client;
	struct v4l2_subdev sd;
	struct media_pad pad;
	struct mutex lock;

	struct gpio_desc *reset_gpio;
	struct gpio_desc *pwdn_gpio;

	struct v4l2_ctrl_handler ctrls;
	struct v4l2_ctrl *exposure;
	struct v4l2_ctrl *gain;
	struct v4l2_ctrl *vblank;
	struct v4l2_ctrl *hblank;
	struct v4l2_ctrl *link_freq;
	struct v4l2_ctrl *pixel_rate;

	const struct ov5648_mode *cur_mode;
	bool streaming;
};

static inline struct ov5648_dev *to_ov5648(struct v4l2_subdev *sd)
{
	return container_of(sd, struct ov5648_dev, sd);
}

static int ov5648_read_reg(struct i2c_client *client, u16 reg, u8 *val)
{
	u8 buf[2] = { reg >> 8, reg & 0xff };
	struct i2c_msg msgs[2] = {
		{ .addr = client->addr, .flags = 0, .len = 2, .buf = buf },
		{ .addr = client->addr, .flags = I2C_M_RD, .len = 1, .buf = val },
	};
	int ret = i2c_transfer(client->adapter, msgs, 2);

	return ret == 2 ? 0 : (ret < 0 ? ret : -EIO);
}

static int ov5648_write_reg(struct i2c_client *client, u16 reg, u8 val)
{
	u8 buf[3] = { reg >> 8, reg & 0xff, val };
	struct i2c_msg msg = {
		.addr = client->addr, .flags = 0, .len = 3, .buf = buf,
	};
	int ret = i2c_transfer(client->adapter, &msg, 1);

	return ret == 1 ? 0 : (ret < 0 ? ret : -EIO);
}

static int ov5648_write_table(struct i2c_client *client,
			      const struct ov5648_regval *regs, size_t count)
{
	size_t i;
	int ret;

	for (i = 0; i < count; i++) {
		if (regs[i].reg == 0xffff) {
			msleep(regs[i].val);
			continue;
		}
		ret = ov5648_write_reg(client, regs[i].reg, regs[i].val);
		if (ret) {
			dev_err(&client->dev, "i2c write 0x%04x=0x%02x failed: %d\n",
				regs[i].reg, regs[i].val, ret);
			return ret;
		}
	}
	return 0;
}

static int ov5648_power_on(struct device *dev)
{
	struct v4l2_subdev *sd = dev_get_drvdata(dev);
	struct ov5648_dev *sensor = to_ov5648(sd);

	/* ACPI _PR0 (P28P, P18P, CLK0) is automatically enabled by ACPI PM on resume */
	if (sensor->pwdn_gpio)
		gpiod_set_value_cansleep(sensor->pwdn_gpio, 1);
	if (sensor->reset_gpio)
		gpiod_set_value_cansleep(sensor->reset_gpio, 1);
	usleep_range(3000, 5000);

	if (sensor->pwdn_gpio)
		gpiod_set_value_cansleep(sensor->pwdn_gpio, 0);
	usleep_range(5000, 8000);

	if (sensor->reset_gpio)
		gpiod_set_value_cansleep(sensor->reset_gpio, 0);
	msleep(20);

	return 0;
}

static int ov5648_power_off(struct device *dev)
{
	struct v4l2_subdev *sd = dev_get_drvdata(dev);
	struct ov5648_dev *sensor = to_ov5648(sd);

	if (sensor->reset_gpio)
		gpiod_set_value_cansleep(sensor->reset_gpio, 1);
	if (sensor->pwdn_gpio)
		gpiod_set_value_cansleep(sensor->pwdn_gpio, 1);
	return 0;
}

static int ov5648_set_exposure(struct ov5648_dev *sensor, u32 exp)
{
	u32 val = exp << 4;
	int ret;

	ret = ov5648_write_reg(sensor->client, OV5648_REG_EXPOSURE_H, (val >> 16) & 0x0f);
	if (ret) return ret;
	ret = ov5648_write_reg(sensor->client, OV5648_REG_EXPOSURE_M, (val >> 8) & 0xff);
	if (ret) return ret;
	return ov5648_write_reg(sensor->client, OV5648_REG_EXPOSURE_L, val & 0xf0);
}

static int ov5648_set_gain(struct ov5648_dev *sensor, u32 gain)
{
	int ret = ov5648_write_reg(sensor->client, OV5648_REG_GAIN_H, (gain >> 8) & 0x03);
	if (ret) return ret;
	return ov5648_write_reg(sensor->client, OV5648_REG_GAIN_L, gain & 0xff);
}

static int ov5648_s_ctrl(struct v4l2_ctrl *ctrl)
{
	struct ov5648_dev *sensor = container_of(ctrl->handler, struct ov5648_dev, ctrls);
	int ret = 0;

	if (!pm_runtime_get_if_in_use(&sensor->client->dev))
		return 0;

	switch (ctrl->id) {
	case V4L2_CID_EXPOSURE:
		ret = ov5648_set_exposure(sensor, ctrl->val);
		break;
	case V4L2_CID_ANALOGUE_GAIN:
		ret = ov5648_set_gain(sensor, ctrl->val);
		break;
	case V4L2_CID_VBLANK: {
		u32 vts = sensor->cur_mode->height + ctrl->val;
		ret = ov5648_write_reg(sensor->client, OV5648_REG_VTS_H, (vts >> 8) & 0xff);
		if (!ret)
			ret = ov5648_write_reg(sensor->client, OV5648_REG_VTS_L, vts & 0xff);
		break;
	}
	default:
		break;
	}

	pm_runtime_put(&sensor->client->dev);
	return ret;
}

static const struct v4l2_ctrl_ops ov5648_ctrl_ops = {
	.s_ctrl = ov5648_s_ctrl,
};

static int ov5648_enum_mbus_code(struct v4l2_subdev *sd,
				 struct v4l2_subdev_state *sd_state,
				 struct v4l2_subdev_mbus_code_enum *code)
{
	if (code->index > 0)
		return -EINVAL;
	code->code = MEDIA_BUS_FMT_SBGGR10_1X10;
	return 0;
}

static int ov5648_enum_frame_size(struct v4l2_subdev *sd,
				  struct v4l2_subdev_state *sd_state,
				  struct v4l2_subdev_frame_size_enum *fse)
{
	if (fse->index >= ARRAY_SIZE(ov5648_modes))
		return -EINVAL;
	if (fse->code != MEDIA_BUS_FMT_SBGGR10_1X10)
		return -EINVAL;

	fse->min_width  = ov5648_modes[fse->index].width;
	fse->max_width  = ov5648_modes[fse->index].width;
	fse->min_height = ov5648_modes[fse->index].height;
	fse->max_height = ov5648_modes[fse->index].height;
	return 0;
}

static void ov5648_fill_fmt(const struct ov5648_mode *mode,
			    struct v4l2_mbus_framefmt *fmt)
{
	fmt->width        = mode->width;
	fmt->height       = mode->height;
	fmt->code         = MEDIA_BUS_FMT_SBGGR10_1X10;
	fmt->field        = V4L2_FIELD_NONE;
	fmt->colorspace   = V4L2_COLORSPACE_RAW;
	fmt->ycbcr_enc    = V4L2_YCBCR_ENC_DEFAULT;
	fmt->quantization = V4L2_QUANTIZATION_FULL_RANGE;
	fmt->xfer_func    = V4L2_XFER_FUNC_NONE;
}

static int ov5648_get_fmt(struct v4l2_subdev *sd,
			  struct v4l2_subdev_state *sd_state,
			  struct v4l2_subdev_format *format)
{
	struct ov5648_dev *sensor = to_ov5648(sd);

	mutex_lock(&sensor->lock);
	if (format->which == V4L2_SUBDEV_FORMAT_TRY)
		format->format = *v4l2_subdev_get_try_format(sd, sd_state, 0);
	else
		ov5648_fill_fmt(sensor->cur_mode, &format->format);
	mutex_unlock(&sensor->lock);
	return 0;
}

static const struct ov5648_mode *ov5648_find_mode(u32 w, u32 h)
{
	const struct ov5648_mode *best = &ov5648_modes[0];
	unsigned int best_diff = UINT_MAX;
	size_t i;

	for (i = 0; i < ARRAY_SIZE(ov5648_modes); i++) {
		unsigned int dw = abs((int)ov5648_modes[i].width - (int)w);
		unsigned int dh = abs((int)ov5648_modes[i].height - (int)h);
		if (dw + dh < best_diff) {
			best_diff = dw + dh;
			best = &ov5648_modes[i];
		}
	}
	return best;
}

static int ov5648_set_fmt(struct v4l2_subdev *sd,
			  struct v4l2_subdev_state *sd_state,
			  struct v4l2_subdev_format *format)
{
	struct ov5648_dev *sensor = to_ov5648(sd);
	const struct ov5648_mode *mode;

	mutex_lock(&sensor->lock);
	if (sensor->streaming) {
		mutex_unlock(&sensor->lock);
		return -EBUSY;
	}

	mode = ov5648_find_mode(format->format.width, format->format.height);
	ov5648_fill_fmt(mode, &format->format);

	if (format->which == V4L2_SUBDEV_FORMAT_TRY) {
		*v4l2_subdev_get_try_format(sd, sd_state, 0) = format->format;
	} else {
		sensor->cur_mode = mode;
		__v4l2_ctrl_modify_range(sensor->vblank, 8, 0x7fff - mode->height,
					 1, mode->vts - mode->height);
		__v4l2_ctrl_s_ctrl(sensor->vblank, mode->vts - mode->height);
		__v4l2_ctrl_modify_range(sensor->hblank, mode->hts - mode->width,
					 mode->hts - mode->width, 1,
					 mode->hts - mode->width);
		__v4l2_ctrl_modify_range(sensor->exposure, 4, mode->vts - 4, 1,
					 mode->vts / 2);
	}
	mutex_unlock(&sensor->lock);
	return 0;
}

static int ov5648_get_selection(struct v4l2_subdev *sd,
				struct v4l2_subdev_state *sd_state,
				struct v4l2_subdev_selection *sel)
{
	switch (sel->target) {
	case V4L2_SEL_TGT_NATIVE_SIZE:
		sel->r.left = 0;
		sel->r.top = 0;
		sel->r.width = OV5648_NATIVE_WIDTH;
		sel->r.height = OV5648_NATIVE_HEIGHT;
		return 0;
	case V4L2_SEL_TGT_CROP:
	case V4L2_SEL_TGT_CROP_DEFAULT:
	case V4L2_SEL_TGT_CROP_BOUNDS:
		sel->r.left = 16;
		sel->r.top = 6;
		sel->r.width = OV5648_ACTIVE_WIDTH;
		sel->r.height = OV5648_ACTIVE_HEIGHT;
		return 0;
	default:
		return -EINVAL;
	}
}

static int ov5648_init_cfg(struct v4l2_subdev *sd,
			   struct v4l2_subdev_state *sd_state)
{
	struct v4l2_mbus_framefmt *fmt = v4l2_subdev_get_try_format(sd, sd_state, 0);
	ov5648_fill_fmt(&ov5648_modes[0], fmt);
	return 0;
}

static int ov5648_s_stream(struct v4l2_subdev *sd, int enable)
{
	struct ov5648_dev *sensor = to_ov5648(sd);
	int ret = 0;

	mutex_lock(&sensor->lock);
	if (sensor->streaming == !!enable) {
		mutex_unlock(&sensor->lock);
		return 0;
	}

	if (enable) {
		ret = pm_runtime_resume_and_get(&sensor->client->dev);
		if (ret < 0)
			goto unlock;

		ov5648_write_reg(sensor->client, OV5648_REG_SW_RESET, 0x01);
		msleep(10);

		ret = ov5648_write_table(sensor->client, ov5648_init_19m2,
					 ARRAY_SIZE(ov5648_init_19m2));
		if (ret)
			goto err_rpm;

		ret = ov5648_write_table(sensor->client, sensor->cur_mode->regs,
					 sensor->cur_mode->n_regs);
		if (ret)
			goto err_rpm;

		/* Write mode VTS so full exposure range works cleanly */
		ov5648_write_reg(sensor->client, OV5648_REG_VTS_H,
				 (sensor->cur_mode->vts >> 8) & 0xff);
		ov5648_write_reg(sensor->client, OV5648_REG_VTS_L,
				 sensor->cur_mode->vts & 0xff);
		/* Upright non-mirrored rear orientation (verified live via 2x2 grid: 0x3820=0x08, 0x3821=0x07) */
		ov5648_write_reg(sensor->client, 0x3820, 0x08);
		ov5648_write_reg(sensor->client, 0x3821, 0x07);
		/* Bright, well-exposed indoor/outdoor default exposure & gain */
		ov5648_set_exposure(sensor, sensor->exposure->val);
		ov5648_set_gain(sensor, sensor->gain->val);

		ret = ov5648_write_reg(sensor->client, OV5648_REG_STREAM_CTRL, 0x01);
		if (ret)
			goto err_rpm;

		sensor->streaming = true;
	} else {
		ov5648_write_reg(sensor->client, OV5648_REG_STREAM_CTRL, 0x00);
		sensor->streaming = false;
		pm_runtime_put(&sensor->client->dev);
	}

	mutex_unlock(&sensor->lock);
	return 0;

err_rpm:
	pm_runtime_put(&sensor->client->dev);
unlock:
	mutex_unlock(&sensor->lock);
	return ret;
}

static const struct v4l2_subdev_video_ops ov5648_video_ops = {
	.s_stream = ov5648_s_stream,
};

static const struct v4l2_subdev_pad_ops ov5648_pad_ops = {
	.init_cfg        = ov5648_init_cfg,
	.enum_mbus_code  = ov5648_enum_mbus_code,
	.enum_frame_size = ov5648_enum_frame_size,
	.get_fmt         = ov5648_get_fmt,
	.set_fmt         = ov5648_set_fmt,
	.get_selection   = ov5648_get_selection,
};

static const struct v4l2_subdev_ops ov5648_subdev_ops = {
	.video = &ov5648_video_ops,
	.pad   = &ov5648_pad_ops,
};

static int ov5648_init_controls(struct ov5648_dev *sensor)
{
	struct v4l2_ctrl_handler *hdl = &sensor->ctrls;
	const struct ov5648_mode *m = sensor->cur_mode;

	v4l2_ctrl_handler_init(hdl, 8);
	hdl->lock = &sensor->lock;

	sensor->exposure = v4l2_ctrl_new_std(hdl, &ov5648_ctrl_ops,
					     V4L2_CID_EXPOSURE, 4, m->vts - 4, 1,
					     m->vts - 24);
	sensor->gain = v4l2_ctrl_new_std(hdl, &ov5648_ctrl_ops,
					 V4L2_CID_ANALOGUE_GAIN, 16, 1023, 1, 160);
	sensor->vblank = v4l2_ctrl_new_std(hdl, &ov5648_ctrl_ops,
					   V4L2_CID_VBLANK, 8, 0x7fff - m->height,
					   1, m->vts - m->height);
	sensor->hblank = v4l2_ctrl_new_std(hdl, &ov5648_ctrl_ops,
					   V4L2_CID_HBLANK, m->hts - m->width,
					   m->hts - m->width, 1, m->hts - m->width);
	if (sensor->hblank)
		sensor->hblank->flags |= V4L2_CTRL_FLAG_READ_ONLY;

	sensor->link_freq = v4l2_ctrl_new_int_menu(hdl, &ov5648_ctrl_ops,
						   V4L2_CID_LINK_FREQ, 0, 0,
						   ov5648_link_freqs);
	if (sensor->link_freq)
		sensor->link_freq->flags |= V4L2_CTRL_FLAG_READ_ONLY;

	sensor->pixel_rate = v4l2_ctrl_new_std(hdl, &ov5648_ctrl_ops,
					       V4L2_CID_PIXEL_RATE,
					       OV5648_PIXEL_RATE, OV5648_PIXEL_RATE,
					       1, OV5648_PIXEL_RATE);

	if (hdl->error) {
		int ret = hdl->error;
		v4l2_ctrl_handler_free(hdl);
		return ret;
	}
	sensor->sd.ctrl_handler = hdl;
	return 0;
}

static int ov5648_probe(struct i2c_client *client)
{
	struct device *dev = &client->dev;
	struct fwnode_handle *ep;
	struct ov5648_dev *sensor;
	u8 id_h = 0, id_l = 0;
	u16 chip_id;
	int ret;

	/* Wait for ipu-bridge + atomisp_gmin_platform to attach fwnode graph & GPIO lookups */
	ep = fwnode_graph_get_next_endpoint(dev_fwnode(dev), NULL);
	if (!ep)
		return -EPROBE_DEFER;
	fwnode_handle_put(ep);

	sensor = devm_kzalloc(dev, sizeof(*sensor), GFP_KERNEL);
	if (!sensor)
		return -ENOMEM;

	sensor->client = client;
	sensor->cur_mode = &ov5648_modes[0];
	mutex_init(&sensor->lock);

	v4l2_i2c_subdev_init(&sensor->sd, client, &ov5648_subdev_ops);

	sensor->reset_gpio = devm_gpiod_get_optional(dev, "reset", GPIOD_OUT_HIGH);
	if (IS_ERR(sensor->reset_gpio))
		return dev_err_probe(dev, PTR_ERR(sensor->reset_gpio), "reset gpio\n");

	sensor->pwdn_gpio = devm_gpiod_get_optional(dev, "powerdown", GPIOD_OUT_HIGH);
	if (IS_ERR(sensor->pwdn_gpio))
		return dev_err_probe(dev, PTR_ERR(sensor->pwdn_gpio), "powerdown gpio\n");

	/* Power on and verify chip ID 0x5648 */
	ret = ov5648_power_on(dev);
	if (ret)
		return ret;

	ret = ov5648_read_reg(client, OV5648_REG_CHIP_ID_H, &id_h);
	if (!ret)
		ret = ov5648_read_reg(client, OV5648_REG_CHIP_ID_L, &id_l);
	if (ret) {
		dev_err(dev, "failed to read OV5648 chip ID: %d\n", ret);
		ov5648_power_off(dev);
		return ret;
	}

	chip_id = ((u16)id_h << 8) | id_l;
	if (chip_id != OV5648_CHIP_ID) {
		dev_err(dev, "unexpected chip ID 0x%04x (expected 0x%04x)\n",
			chip_id, OV5648_CHIP_ID);
		ov5648_power_off(dev);
		return -ENODEV;
	}
	dev_info(dev, "OV5648 5MP rear camera detected (chip_id=0x%04x)\n", chip_id);

	ret = ov5648_init_controls(sensor);
	if (ret) {
		ov5648_power_off(dev);
		return ret;
	}

	sensor->sd.flags |= V4L2_SUBDEV_FL_HAS_DEVNODE;
	sensor->sd.entity.function = MEDIA_ENT_F_CAM_SENSOR;
	sensor->pad.flags = MEDIA_PAD_FL_SOURCE;
	ret = media_entity_pads_init(&sensor->sd.entity, 1, &sensor->pad);
	if (ret)
		goto err_ctrls;

	pm_runtime_set_active(dev);
	pm_runtime_enable(dev);
	pm_runtime_set_autosuspend_delay(dev, 1000);
	pm_runtime_use_autosuspend(dev);

	ret = v4l2_async_register_subdev_sensor(&sensor->sd);
	if (ret) {
		dev_err(dev, "v4l2_async_register_subdev_sensor failed: %d\n", ret);
		goto err_rpm;
	}

	pm_runtime_idle(dev);
	return 0;

err_rpm:
	pm_runtime_disable(dev);
	pm_runtime_set_suspended(dev);
	media_entity_cleanup(&sensor->sd.entity);
err_ctrls:
	v4l2_ctrl_handler_free(&sensor->ctrls);
	ov5648_power_off(dev);
	return ret;
}

static void ov5648_remove(struct i2c_client *client)
{
	struct v4l2_subdev *sd = i2c_get_clientdata(client);
	struct ov5648_dev *sensor = to_ov5648(sd);

	v4l2_async_unregister_subdev(&sensor->sd);
	media_entity_cleanup(&sensor->sd.entity);
	v4l2_ctrl_handler_free(&sensor->ctrls);
	pm_runtime_disable(&client->dev);
	if (!pm_runtime_status_suspended(&client->dev))
		ov5648_power_off(&client->dev);
	pm_runtime_set_suspended(&client->dev);
	mutex_destroy(&sensor->lock);
}

static const struct dev_pm_ops ov5648_pm_ops = {
	SET_RUNTIME_PM_OPS(ov5648_power_off, ov5648_power_on, NULL)
};

static const struct acpi_device_id ov5648_acpi_ids[] = {
	{ "INT33BE", 0 },
	{ "OVTI5648", 0 },
	{ }
};
MODULE_DEVICE_TABLE(acpi, ov5648_acpi_ids);

static struct i2c_driver ov5648_driver = {
	.driver = {
		.name = "ov5648_edison",
		.pm = &ov5648_pm_ops,
		.acpi_match_table = ov5648_acpi_ids,
	},
	.probe = ov5648_probe,
	.remove = ov5648_remove,
};
module_i2c_driver(ov5648_driver);

MODULE_DESCRIPTION("OmniVision OV5648 5MP rear camera driver for bq Edison 3 Mini (AtomISP2400)");
MODULE_LICENSE("GPL");
