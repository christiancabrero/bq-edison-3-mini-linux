DefinitionBlock ("", "SSDT", 2, "BQEDSN", "GT9271", 0x00000004)
{
    External (\_SB, DeviceObj)
    External (\_SB.GPO0, DeviceObj)
    External (\_SB.GPO1, DeviceObj)
    External (\_SB.GPO2, DeviceObj)

    Scope (\_SB)
    {
        // Software bit-banged I2C bus (i2c-gpio via ACPI HID LOON0005) on Bay Trail
        // SIO_I2C3_DATA/CLK (GPO0 pins 84 & 85, keeping BIOS 2k Ohm pull-ups).
        // Bypasses the Intel Bay Trail 80860F41:03 DesignWare hardware I2C controller
        // which suffers from -121 / lost arbitration / -110 timeouts with Goodix GT9271.
        Device (IGP4)
        {
            Name (_HID, "LOON0005")
            Name (_UID, One)
            Name (_DEP, Package (0x01)
            {
                \_SB.GPO0
            })

            Name (_DSD, Package (0x02)
            {
                ToUUID ("daffd814-6eba-4d8c-8a91-bc9bbf4aa301"),
                Package ()
                {
                    Package (0x02) { "sda-gpios", Package (0x04) { \_SB.IGP4, Zero, Zero, Zero } },
                    Package (0x02) { "scl-gpios", Package (0x04) { \_SB.IGP4, One, Zero, Zero } },
                    Package (0x02) { "i2c-gpio,delay-us", 0x00000006 },
                    Package (0x02) { "i2c-gpio,timeout-ms", 0x00000064 }
                }
            })

            Method (_CRS, 0, Serialized)
            {
                Name (RBUF, ResourceTemplate ()
                {
                    GpioIo (Exclusive, PullDefault, 0x0000, 0x0000, IoRestrictionNone,
                        "\\_SB.GPO0", 0x00, ResourceConsumer, , )
                        {
                            0x0054 // Pin 84 = SIO_I2C3_DATA (SDA)
                        }
                    GpioIo (Exclusive, PullDefault, 0x0000, 0x0000, IoRestrictionNone,
                        "\\_SB.GPO0", 0x00, ResourceConsumer, , )
                        {
                            0x0055 // Pin 85 = SIO_I2C3_CLK (SCL)
                        }
                })
                Return (RBUF)
            }

            Method (_STA, 0, NotSerialized)
            {
                Return (0x0F)
            }

            Device (GT92)
            {
                Name (_HID, "GDIX1001")
                Name (_CID, "GDIX1001")
                Name (_S0W, Zero)
                Name (_DEP, Package (0x02)
                {
                    \_SB.GPO1,
                    \_SB.GPO2
                })

                Method (_CRS, 0, Serialized)
                {
                    Name (RBUF, ResourceTemplate ()
                    {
                        I2cSerialBusV2 (0x0014, ControllerInitiated, 0x000186A0,
                            AddressingMode7Bit, "\\_SB.IGP4",
                            0x00, ResourceConsumer, , Exclusive,
                            )
                        Interrupt (ResourceConsumer, Edge, ActiveLow, Exclusive, ,, )
                        {
                            0x00000044,
                        }
                        GpioIo (Exclusive, PullDefault, 0x0000, 0x0000, IoRestrictionOutputOnly,
                            "\\_SB.GPO1", 0x00, ResourceConsumer, , )
                            {
                                0x001A // Pin 26 = Goodix Reset
                            }
                        GpioIo (Exclusive, PullDefault, 0x0000, 0x0000, IoRestrictionNone,
                            "\\_SB.GPO2", 0x00, ResourceConsumer, , )
                            {
                                0x0003 // Pin 3 = Goodix Interrupt (IO-APIC IRQ 68)
                            }
                    })
                    Return (RBUF)
                }

                Method (_STA, 0, NotSerialized)
                {
                    Return (0x0F)
                }
            }
        }
    }
}
