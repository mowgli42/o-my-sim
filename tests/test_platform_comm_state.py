import unittest

from uci_common.commlink_messages import (
    CommLinkStatusReport,
    build_status_report_xml,
)
from uci_common.platform_comm_state import PlatformCommState, reset_platform_comm_state
from uci_common.topics import TOPIC_COMMLINK_STATUS


class PlatformCommStateTests(unittest.TestCase):
    def setUp(self) -> None:
        reset_platform_comm_state()
        self.state = PlatformCommState()

    def tearDown(self) -> None:
        reset_platform_comm_state()

    def test_ingest_status_maps_to_platform_subsystems(self) -> None:
        report = CommLinkStatusReport(
            message_id="m1",
            link_id="link-004",
            resource_id="res-iridium-lband",
            status="active",
            billing_model="pay_per_minute",
            billing_label="$/MIN",
            reservation_status="approved",
            used_minutes=3,
            estimated_cost=0.5,
            endpoint_contact_refs=["c008-aircraft-eagle-one"],
        )
        xml = build_status_report_xml(report)
        self.state.ingest(TOPIC_COMMLINK_STATUS, xml)
        subs = self.state.platform_subsystems("COAL-F15C-01")
        self.assertEqual(subs.get("satcom:res-iridium-lband"), "RESERVED")

    def test_idempotent_link_update(self) -> None:
        report = CommLinkStatusReport(
            message_id="m2",
            link_id="link-005",
            resource_id="res-vhf-net",
            status="unavailable",
            billing_model="owned",
            billing_label="OWNED",
            reservation_status="none",
            used_minutes=0,
            estimated_cost=0.0,
            endpoint_contact_refs=["c005-mobile-unit-bravo"],
        )
        xml = build_status_report_xml(report)
        self.state.ingest(TOPIC_COMMLINK_STATUS, xml)
        self.state.ingest(TOPIC_COMMLINK_STATUS, xml)
        subs = self.state.platform_subsystems("COAL-FA18-01")
        self.assertEqual(subs.get("radio:res-vhf-net"), "UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()
