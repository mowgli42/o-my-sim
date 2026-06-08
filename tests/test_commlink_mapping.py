import unittest

from uci_common.commlink_mapping import (
    CommlinkPlatformMapping,
    METERED_ACTIVE_SUBSYSTEM,
    ONLINE_SUBSYSTEM,
    UNAVAILABLE_SUBSYSTEM,
    map_status_to_subsystem_value,
    platform_has_usable_comms,
)
from uci_common.commlink_messages import CommLinkStatusReport


class CommlinkMappingTests(unittest.TestCase):
    def test_contact_maps_to_coalition_platform(self) -> None:
        mapping = CommlinkPlatformMapping.load()
        self.assertEqual(mapping.platform_for_contact("c008-aircraft-eagle-one"), "COAL-F15C-01")

    def test_resource_subsystem_key(self) -> None:
        mapping = CommlinkPlatformMapping.load()
        self.assertEqual(mapping.subsystem_key("res-iridium-lband"), "satcom:res-iridium-lband")

    def test_metered_status_maps_to_metered_active(self) -> None:
        report = CommLinkStatusReport(
            message_id="",
            link_id="link-004",
            resource_id="res-iridium-lband",
            status="active",
            billing_model="pay_per_minute",
            billing_label="$/MIN",
            reservation_status="none",
            used_minutes=5,
            estimated_cost=1.5,
        )
        self.assertEqual(map_status_to_subsystem_value(report), METERED_ACTIVE_SUBSYSTEM)

    def test_unavailable_status(self) -> None:
        report = CommLinkStatusReport(
            message_id="",
            link_id="link-005",
            resource_id="res-vhf-net",
            status="unavailable",
            billing_model="owned",
            billing_label="OWNED",
            reservation_status="none",
            used_minutes=0,
            estimated_cost=0.0,
        )
        self.assertEqual(map_status_to_subsystem_value(report), UNAVAILABLE_SUBSYSTEM)

    def test_platform_has_usable_comms(self) -> None:
        mapping = CommlinkPlatformMapping.load()
        subs = {"satcom:res-iridium-lband": ONLINE_SUBSYSTEM, "radar": "ONLINE"}
        self.assertTrue(platform_has_usable_comms(subs, mapping))
        subs["satcom:res-iridium-lband"] = UNAVAILABLE_SUBSYSTEM
        self.assertFalse(platform_has_usable_comms(subs, mapping))


if __name__ == "__main__":
    unittest.main()
