"""ISTA Connection Manager entry point.

Switches the diagnostic interface configured in EDIABAS.ini between K+D/CAN
(STD:OBD) and Ethernet (ENET) and keeps the K+D/CAN adapter on COM1 / 1 ms.
"""
from ista_configurator.app import main


if __name__ == "__main__":
    main()
