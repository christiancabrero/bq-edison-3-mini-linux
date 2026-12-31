DefinitionBlock ("", "SSDT", 2, "BQEDSN", "CAMISP", 0x00000002)
{
    External (\_SB.I2C2, DeviceObj)
    External (\_SB.I2C5, DeviceObj)
    External (\_SB.I2C5.PMI1, DeviceObj)
    External (\_SB.GPO1, DeviceObj)
    External (\_SB.P28P, PowerResObj)
    External (\_SB.P18P, PowerResObj)
    External (\_SB.I2C2.CLK1, PowerResObj)

    Scope (\_SB.I2C2)
    {
        // Hardware-verified Front Camera: OmniVision OV2680 (chip ID 0x2680 @ I2C2:0x36)
        // Power rails: P28P (AXP288 ALDO1 2.8V), P18P (AXP288 ELDO2 1.8V), CLK1 (19.2 MHz)
        // Powerdown GPIO: GPO1 pin 22 (0x16), active-low (physical HIGH = sensor ON)
        Device (CAMF)
        {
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
            Method (_PLD, 0, Serialized)
            {
                Return (PLDB)
            }
            Method (_STA, 0, NotSerialized)
            {
                Return (0x0F)
            }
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
                // Sensor module ID
                If ((Arg0 == ToUUID ("822ace8f-2814-4174-a56b-5f029fe079ee")))
                {
                    Return ("OV2680_BQ_EDISON3")
                }
                // Intel AtomISP GPIO info DSM:
                //   Function 1: count = 1
                //   Function 2: pin=0x16 (22), type=0x01 (powerdown-gpios), sensor_on_val=0x01 (active-low)
                If ((Arg0 == ToUUID ("79234640-9e10-4fea-a5c1-b5aa8b19756f")))
                {
                    If ((Arg2 == One))  { Return (One) }
                    If ((Arg2 == 0x02)) { Return (0x01001601) }
                }
                // AtomISP CSI config DSM (CsiLanes=1, CsiPort=0 for CLK1 front camera)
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
}
