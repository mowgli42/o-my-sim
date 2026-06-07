"""Agent suggestion messages (program extension OMY-GW-1)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass

from uci_common.gw_messages import NS_GW, NS_UCI, _header, _q, _text, _xml


@dataclass
class AgentSuggestion:
    suggestion_id: str
    target_entity_id: str
    suggested_role: str
    priority: int
    reason: str
    requires_approval: bool = True
    target_name: str = ""
    suggested_platform_id: str = ""


def build_agent_suggestion_xml(s: AgentSuggestion) -> str:
    root = _header("AgentSuggestion", "mission-advisor")
    body = ET.SubElement(root, f"{{{NS_GW}}}AgentSuggestion")
    body.append(_q("SuggestionID", NS_GW, s.suggestion_id))
    body.append(_q("TargetEntityID", NS_GW, s.target_entity_id))
    if s.target_name:
        body.append(_q("TargetName", NS_GW, s.target_name))
    body.append(_q("SuggestedRole", NS_GW, s.suggested_role))
    body.append(_q("Priority", NS_GW, s.priority))
    body.append(_q("Reason", NS_GW, s.reason))
    body.append(_q("RequiresApproval", NS_GW, "true" if s.requires_approval else "false"))
    if s.suggested_platform_id:
        body.append(_q("SuggestedPlatformID", NS_GW, s.suggested_platform_id))
    return _xml(root)


def parse_agent_suggestion_xml(xml_body: str) -> AgentSuggestion:
    root = ET.fromstring(xml_body)
    body = root.find(f"{{{NS_GW}}}AgentSuggestion")
    if body is None:
        raise ValueError("Missing AgentSuggestion body")
    return AgentSuggestion(
        suggestion_id=_text(body, "SuggestionID") or "",
        target_entity_id=_text(body, "TargetEntityID") or "",
        suggested_role=_text(body, "SuggestedRole") or "STRIKE",
        priority=int(float(_text(body, "Priority") or 1)),
        reason=_text(body, "Reason") or "",
        requires_approval=(_text(body, "RequiresApproval") or "true").lower() == "true",
        target_name=_text(body, "TargetName") or "",
        suggested_platform_id=_text(body, "SuggestedPlatformID") or "",
    )
