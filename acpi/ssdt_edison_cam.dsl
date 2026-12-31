/*
 * ACPI SSDT for bq Edison 3 Mini (Intel Atom Z3735F Bay Trail + AtomISP2400)
 * Declares BOTH hardware-verified MIPI CSI-2 cameras:
 *   1. Front 2MP OmniVision OV2680 on \_SB.I2C2 @ 0x36 (CsiPort=0, 1 lane, CLK1, GPO1:22)
 *   2. Rear  5MP OmniVision OV5648 on \_SB.I2C3 @ 0x36 (CsiPort=1, 2 lanes, CLK0, GPO1:17 & 21)
 */
DefinitionBlock ("", "SSDT", 2, "EDISON", "CAMDUAL", 0x00000002)
{
    External (_SB_.I2C2, DeviceObj)
    External (_SB_.I2C3, DeviceObj)
    External (_SB_.I2C5, DeviceObj)
    External (_SB_.I2C5.PMI1, DeviceObj)
    External (_SB_.GPO1, DeviceObj)
    External (_SB_.P28P, PowerResObj)
    External (_SB_.P18P, PowerResObj)
    External (_SB_.I2C2.CLK0, PowerResObj)
    External (_SB_.I2C2.CLK1, PowerResObj)

    /* --- FRONT 2MP CAMERA: OmniVision OV2680 on I2C2 @ 0x36 --- */
    Scope (\_SB.I2C2)
    {
        Device (CAMF)
        {
            Name (_ADR, Zero)
            Name (_HID, "OVTI2680")
            Name (_CID, "OVTI2680")
            Name (_SUB, "INTL0000")
            Name (_DDN, "OV2680")
            Name (_UID, One)
            Name (_DEP, Package (0x03)
            {
                \_SB.I2C5,
                \_SB.I2C5.PMI1,
                \_SB.GPO1
            })
            Name (_PR0, Package (0x03)
            {
                \_SB.P28P,
                \_SB.P18P,
                \_SB.I2C2.CLK1
            })
            Name (PLDB, Package (0x01)
            {
                Buffer (0x14)
                {
                    0x82, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                    0x61, 0x0C, 0x00, 0x00, 0x03, 0x00, 0x00, 0x00,
                    0xFF, 0xFF, 0xFF, 0xFF
                }
            })
            Method (_PLD, 0, Serialized) { Return (PLDB) }
            Method (_STA, 0, NotSerialized) { Return (0x0F) }
            Method (_CRS, 0, Serialized)
            {
                Name (SBUF, ResourceTemplate ()
                {
                    GpioIo (Exclusive, PullDefault, 0x0000, 0x0000, IoRestrictionOutputOnly,
                        "\\_SB.GPO1", 0x00, ResourceConsumer, , )
                        {
                            0x0016 // Pin 22 = OV2680 powerdown (active-low: 1=ON, 0=OFF)
                        }
                    I2cSerialBusV2 (0x0036, ControllerInitiated, 0x00061A80,
                        AddressingMode7Bit, "\\_SB.I2C2",
                        0x00, ResourceConsumer, , Exclusive, )
                })
                Return (SBUF)
            }
            Method (_DSM, 4, NotSerialized)
            {
                If ((Arg0 == ToUUID ("822ace8f-2814-4174-a56b-5f029fe079ee")))
                {
                    Return ("OV2680_BQ_EDISON3")
                }
                If ((Arg0 == ToUUID ("79234640-9e10-4fea-a5c1-b5aa8b19756f")))
                {
                    If ((Arg2 == One))  { Return (One) }
                    If ((Arg2 == 0x02)) { Return (0x01001601) }
                }
                If ((Arg0 == ToUUID ("dc2f6c4f-045b-4f1d-97b9-882a6860a4be")))
                {
                    Return (Package (0x04)
                    {
                        "CsiPort", "0",
                        "CsiLanes", "1"
                    })
                }
                Return (Zero)
            }
        }
    }

    /* --- REAR 5MP CAMERA: OmniVision OV5648 on I2C3 @ 0x36 (chip ID 0x5648 verified live) --- */
    Scope (\_SB.I2C3)
    {
        Device (CAMR)
        {
            Name (_ADR, Zero)
            Name (_HID, "INT33BE")
            Name (_CID, "INT33BE")
            Name (_SUB, "INTL0000")
            Name (_DDN, "OV5648")
            Name (_UID, One)
            Name (_DEP, Package (0x03)
            {
                \_SB.I2C5,
                \_SB.I2C5.PMI1,
                \_SB.GPO1
            })
            Name (_PR0, Package (0x03)
            {
                \_SB.P28P,
                \_SB.P18P,
                \_SB.I2C2.CLK0
            })
            /* _PLD: Panel=5 (Back), UserVisible=1 */
            Name (PLDB, Package (0x01)
            {
                Buffer (0x14)
                {
                    0x82, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                    0x69, 0x0C, 0x00, 0x00, 0x03, 0x00, 0x00, 0x00,
                    0xFF, 0xFF, 0xFF, 0xFF
                }
            })
            Method (_PLD, 0, Serialized) { Return (PLDB) }
            Method (_STA, 0, NotSerialized) { Return (0x0F) }
            Method (_CRS, 0, Serialized)
            {
                Name (SBUF, ResourceTemplate ()
                {
                    GpioIo (Exclusive, PullDefault, 0x0000, 0x0000, IoRestrictionOutputOnly,
                        "\\_SB.GPO1", 0x00, ResourceConsumer, , )
                        {
                            0x0011 // Pin 17 = OV5648 reset (active-low: 1=ON, 0=RESET)
                        }
                    GpioIo (Exclusive, PullDefault, 0x0000, 0x0000, IoRestrictionOutputOnly,
                        "\\_SB.GPO1", 0x00, ResourceConsumer, , )
                        {
                            0x0015 // Pin 21 = OV5648 powerdown (active-low: 1=ON, 0=PWDN)
                        }
                    I2cSerialBusV2 (0x0036, ControllerInitiated, 0x00061A80,
                        AddressingMode7Bit, "\\_SB.I2C3",
                        0x00, ResourceConsumer, , Exclusive, )
                })
                Return (SBUF)
            }
            Method (_DSM, 4, NotSerialized)
            {
                If ((Arg0 == ToUUID ("822ace8f-2814-4174-a56b-5f029fe079ee")))
                {
                    Return ("OV5648_BQ_EDISON3")
                }
                // Intel AtomISP GPIO info DSM:
                //   Func 1: count = 2
                //   Func 2: pin=0x11 (17), type=0x00 (reset-gpios), sensor_on_val=0x01 (active-low)
                //   Func 3: pin=0x15 (21), type=0x01 (powerdown-gpios), sensor_on_val=0x01 (active-low)
                If ((Arg0 == ToUUID ("79234640-9e10-4fea-a5c1-b5aa8b19756f")))
                {
                    If ((Arg2 == One))  { Return (0x02) }
                    If ((Arg2 == 0x02)) { Return (0x01001100) }
                    If ((Arg2 == 0x03)) { Return (0x01001501) }
                }
                // AtomISP CSI config DSM (CsiPort=1, CsiLanes=2 for CLK0 rear 5MP camera)
                If ((Arg0 == ToUUID ("dc2f6c4f-045b-4f1d-97b9-882a6860a4be")))
                {
                    Return (Package (0x04)
                    {
                        "CsiPort", "1",
                        "CsiLanes", "2"
                    })
                }
                Return (Zero)
            }
        }
    }
}
