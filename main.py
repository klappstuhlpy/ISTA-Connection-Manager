"""ISTA Connection Manager entry point.

Switches the diagnostic interface configured in EDIABAS.ini between K+D/CAN
(STD:OBD) and Ethernet (ENET). Uses EasyConnect to apply the setting and then
patches the ``Interface=`` entry in the EDIABAS.ini files used by INPA / ISTA.
"""
from ista_configurator.app import ConfiguratorGUI


if __name__ == "__main__":
    ConfiguratorGUI().run()
