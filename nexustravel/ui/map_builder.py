"""Folium map builder for visualizing hotels and attractions."""

from __future__ import annotations

from typing import TYPE_CHECKING

import folium

from nexustravel.models.schemas import Attraction, GeoLocation, HotelOption
from nexustravel.ui.styles import AGENT_COLORS

if TYPE_CHECKING:
    pass


def build_map(
    center: GeoLocation,
    hotels: list[HotelOption] | None = None,
    attractions: list[Attraction] | None = None,
    zoom_start: int = 13,
) -> folium.Map:
    """Build a Folium map centered on the destination with markers."""
    m = folium.Map(
        location=[center.lat, center.lon],
        zoom_start=zoom_start,
        tiles="CartoDB dark_matter",
    )

    # Hotel markers (purple)
    if hotels:
        hotel_color = AGENT_COLORS["hotels"]
        for hotel in hotels:
            if not hotel.location:
                continue
            folium.CircleMarker(
                location=[hotel.location.lat, hotel.location.lon],
                radius=6,
                color=hotel_color,
                fill=True,
                fill_color=hotel_color,
                fill_opacity=0.7,
                popup=folium.Popup(
                    f"<b>{hotel.name}</b><br>"
                    f"{hotel.accommodation_type.value.title()}<br>"
                    f"${hotel.price_per_night:.0f}/night"
                    f"{'<br>★ ' + str(hotel.rating) if hotel.rating else ''}",
                    max_width=250,
                ),
                tooltip=hotel.name,
            ).add_to(m)

    # Attraction markers (green)
    if attractions:
        attraction_color = AGENT_COLORS["activities"]
        for attr in attractions:
            if not attr.location:
                continue
            folium.CircleMarker(
                location=[attr.location.lat, attr.location.lon],
                radius=5,
                color=attraction_color,
                fill=True,
                fill_color=attraction_color,
                fill_opacity=0.7,
                popup=folium.Popup(
                    f"<b>{attr.name}</b><br>"
                    f"{attr.category.title()}<br>"
                    f"{'$' + str(int(attr.price)) if attr.price > 0 else 'Free'}",
                    max_width=250,
                ),
                tooltip=attr.name,
            ).add_to(m)

    # Destination center marker
    folium.Marker(
        location=[center.lat, center.lon],
        popup=f"<b>{center.name}</b>",
        tooltip=center.name or "Destination",
        icon=folium.Icon(color="red", icon="star", prefix="fa"),
    ).add_to(m)

    # Legend
    legend_html = """
    <div style="position:fixed; bottom:30px; left:30px; z-index:1000;
         background:rgba(15,23,42,0.9); padding:12px 16px; border-radius:8px;
         border:1px solid #334155; font-size:13px; color:#e2e8f0;">
        <b>Legend</b><br>
        <span style="color:#a855f7;">●</span> Hotels<br>
        <span style="color:#22c55e;">●</span> Attractions<br>
        <span style="color:#ef4444;">★</span> Destination
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    return m
