# Open Arsenal / OMS / UCI Messaging Overview: ADS-B Entity Processing Example

## Introduction

The Open Arsenal initiative leverages **Open Mission Systems (OMS)** and the **Universal Command and Control Interface (UCI)** for standardized messaging between services. UCI defines a machine-to-machine messaging standard using an XML Schema (XSD). Messages are exchanged over the OMS **Abstract Service Bus (ASB)**, typically using publish/subscribe patterns for situational awareness data. This enables loose coupling, modularity, and rapid integration of services such as sensors, processors, and displays.

Key characteristics:
- Messages are schema-defined (UCI XSD).
- Support for headers (metadata) and payloads.
- Technology-agnostic transport (can be XML, binary encodings, etc., over various buses).
- Aligns with MOSA principles for interoperability and vendor independence.

## Services in the Example Scenario

- **ADS-B Sensor Service**: Ingests live ADS-B (Automatic Dependent Surveillance-Broadcast) feeds and publishes raw entity/track data (aircraft positions, velocities, identifications).
- **Entity Sorter Service**: Subscribes to raw entity data, applies categorization logic (e.g., by ICAO aircraft category, altitude band, speed, or custom threat/commercial assessment), and publishes enriched categorized entities.
- **Entity Display Service**: Subscribes to categorized (or raw) entity messages to render visualizations (e.g., geospatial map, table view, alerts).

## Required Messages

For this ADS-B entity flow, the following UCI-aligned message types are required (illustrative, based on typical situational awareness and data exchange patterns in UCI/OMS):

1. **TrackReport** (or EntityUpdate / SituationalAwarenessData):  
   - Published by the ADS-B Sensor Service.  
   - Contains core entity data: ID, position, velocity, identification, timestamps.

2. **CategorizedEntity** (or EntityClassificationUpdate):  
   - Published by the Entity Sorter Service.  
   - References the original track and adds categorization metadata (categories, tags, confidence, threat level).

3. (Optional) Subscription/Registration messages or service discovery (handled by OMS ASB infrastructure).  
   - Display and Sorter services subscribe to relevant topics (e.g., `TrackReport` and `CategorizedEntity`).

These messages support pub/sub for real-time data distribution and maintain backward compatibility with legacy OMS/UCI implementations.

## Message Flow

1. ADS-B Sensor publishes `TrackReport` messages at regular intervals (e.g., every few seconds).
2. Entity Sorter subscribes to `TrackReport`, processes locally, and publishes `CategorizedEntity`.
3. Entity Display subscribes to `CategorizedEntity` (and optionally raw `TrackReport`) for rendering.
4. All services interact via the standardized ASB without direct point-to-point coupling.

This flow demonstrates the "plug-and-play" nature of Open Arsenal services.

## Sample XML Message Formats

UCI messages follow an XML structure with a common header and type-specific payload. Below are illustrative examples (not official production schemas; for demonstration only. Real implementations reference the UCI XSD available in Open Arsenal repositories).

### 1. TrackReport from ADS-B Sensor Service

```xml
<?xml version="1.0" encoding="UTF-8"?>
<uci:Message xmlns:uci="urn:uci:standard:1.0"
             xmlns:entity="urn:uci:entity:1.0">
  <uci:Header>
    <uci:MessageID>TRACK-1234567890</uci:MessageID>
    <uci:Timestamp>2026-05-27T21:00:00Z</uci:Timestamp>
    <uci:Sender>ADS-B-Sensor-Service-01</uci:Sender>
    <uci:MessageType>TrackReport</uci:MessageType>
    <uci:Priority>High</uci:Priority>
  </uci:Header>
  <entity:TrackReport>
    <entity:TrackID>ADS-B-ABC123</entity:TrackID>
    <entity:Callsign>N123AB</entity:Callsign>
    <entity:ICAOAddress>ABC123</entity:ICAOAddress>
    <entity:Position>
      <entity:Latitude>28.1023</entity:Latitude>
      <entity:Longitude>-80.6451</entity:Longitude>
      <entity:AltitudeFeet>35000</entity:AltitudeFeet>
      <entity:AltitudeType>Pressure</entity:AltitudeType>
    </entity:Position>
    <entity:Velocity>
      <entity:GroundSpeedKts>450</entity:GroundSpeedKts>
      <entity:HeadingDeg>270</entity:HeadingDeg>
      <entity:VerticalRateFpm>0</entity:VerticalRateFpm>
    </entity:Velocity>
    <entity:Identification>
      <entity:AircraftType>Commercial Jet</entity:AircraftType>
      <entity:Mode3ACode>1234</entity:Mode3ACode>
      <entity:Category>Passenger</entity:Category>
    </entity:Identification>
    <entity:Quality>
      <entity:PositionAccuracy>High</entity:PositionAccuracy>
    </entity:Quality>
  </entity:TrackReport>
</uci:Message>
```

### 2. CategorizedEntity from Entity Sorter Service

```xml
<?xml version="1.0" encoding="UTF-8"?>
<uci:Message xmlns:uci="urn:uci:standard:1.0"
             xmlns:cat="urn:uci:categorization:1.0">
  <uci:Header>
    <uci:MessageID>CAT-0987654321</uci:MessageID>
    <uci:Timestamp>2026-05-27T21:00:05Z</uci:Timestamp>
    <uci:Sender>Entity-Sorter-Service-01</uci:Sender>
    <uci:MessageType>CategorizedEntity</uci:MessageType>
    <uci:ReferenceMessageID>TRACK-1234567890</uci:ReferenceMessageID>
  </uci:Header>
  <cat:CategorizedEntity>
    <cat:OriginalTrackID>ADS-B-ABC123</cat:OriginalTrackID>
    <cat:PrimaryCategory>High-Altitude-Commercial</cat:PrimaryCategory>
    <cat:SubCategory>Passenger-Jet</cat:SubCategory>
    <cat:ThreatAssessment>
      <cat:Level>Low</cat:Level>
      <cat:Confidence>0.95</cat:Confidence>
    </cat:ThreatAssessment>
    <cat:Tags>
      <cat:Tag>Commercial</cat:Tag>
      <cat:Tag>Non-Threat</cat:Tag>
      <cat:Tag>Above-30000ft</cat:Tag>
    </cat:Tags>
    <cat:SortingMetadata>
      <cat:SortCriteria>Altitude + ICAO Category</cat:SortCriteria>
    </cat:SortingMetadata>
  </cat:CategorizedEntity>
</uci:Message>
```

### 3. Example Usage in Display Service

The Display Service would consume the above messages (no new message type needed for basic subscription). It could optionally publish a `DisplayAcknowledgement` or request-specific data if using request/response.

## Notes and Alignment

- **Official UCI 2.5 mapping**: Illustrative names such as `TrackReport` and `CategorizedEntity` are pedagogical. For implementation, use UCI elements such as **`Entity`** and **`EntityNotification`** — see [docs/UCI_MESSAGE_MAPPING.md](docs/UCI_MESSAGE_MAPPING.md) and schemas at [open-arsenal/uci/standard](https://gitlab.com/open-arsenal/uci/standard).
- **Legacy Alignment**: These build directly on existing UCI message catalogs for situational awareness (tracks/entities).
- **New Technologies**: Easily integrates AI/ML for advanced sorting (e.g., dynamic categorization) and modern transports (e.g., via AMS GRA high-speed interfaces).
- **Extensibility**: New categories or fields can be added without breaking subscribers due to schema evolution and loose coupling.
- Full official UCI schemas and examples are available in the Open Arsenal GitLab repositories (https://gitlab.com/open-arsenal).

This markdown demonstrates how Open Arsenal enables a modular, service-oriented approach to military aerospace messaging. The file can be extended with more message types or real XSD references as needed.
