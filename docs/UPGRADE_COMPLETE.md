# ServiceSphere — Location & Navigation Upgrade

The project now includes a two-sided location/navigation system built on the existing database location fields.

## Highlights
- Provider business/shop location editor on the provider dashboard and profile.
- Leaflet + OpenStreetMap map selection and draggable provider marker.
- Browser GPS support with manual-map fallback.
- Customer private service location editor.
- Booking-specific customer service location.
- Customer booking map selector and saved-location reuse.
- Provider search map with business-location markers and approximate Haversine distance.
- Customer → provider route using OSRM when available.
- Provider → assigned customer route using OSRM when available.
- External Google Maps navigation fallback.
- Customer locations are excluded from public provider-search maps/API.
- Mobile-friendly location cards and large location controls.
- Provider registration now requires a business address and valid business coordinates.

## Database reuse
No duplicate location fields/tables were introduced.

Existing fields reused:
- `providers.address`, `providers.latitude`, `providers.longitude`
- `bookings.service_address`, `bookings.service_latitude`, `bookings.service_longitude`
- `customer_locations.address`, `customer_locations.latitude`, `customer_locations.longitude`

No database reset or destructive migration was performed.

See `LOCATION_UPGRADE_REPORT.md` for the pre-change inspection and validation notes.
