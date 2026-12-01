"""Geographic context derived from the RDF/OWL reference graph."""

import math

from rdflib.namespace import RDF, RDFS

from .rental_ontology import RW, build_ontology
from ..datasets.geography import haversine_km


def nearest_reference(graph, latitude, longitude, class_uri):

    candidates = []

    for place in graph.subjects(RDF.type, class_uri):

        location = graph.value(place, RW.hasLocation)

        if location is None:
            continue

        lat = graph.value(location, RW.latitude)
        lon = graph.value(location, RW.longitude)
        label = graph.value(place, RDFS.label)

        if lat is None or lon is None or label is None:
            continue

        distance = haversine_km(
            latitude,
            longitude,
            float(lat),
            float(lon)
        )

        candidates.append({
            "name": str(label),
            "resource_uri": str(place),
            "distance_km": distance,
            "coordinate_status": str(
                graph.value(location, RW.coordinateStatus)
                or "unverified"
            )
        })

    if not candidates:
        return None

    result = min(
        candidates,
        key=lambda item: (
            item["distance_km"],
            item["resource_uri"]
        )
    )

    result["distance_km"] = round(
        result["distance_km"], 3
    )

    return result


def analyze_ontology_location(latitude, longitude):

    latitude = float(latitude)
    longitude = float(longitude)

    if not (
        math.isfinite(latitude)
        and math.isfinite(longitude)
        and 40.05 <= latitude <= 40.26
        and 44.40 <= longitude <= 44.62
    ):
        raise ValueError("Invalid Yerevan coordinates")

    graph = build_ontology(include_examples=False)

    return {
        "nearest_metro": nearest_reference(
            graph, latitude, longitude, RW.MetroStation
        ),
        "nearest_university": nearest_reference(
            graph, latitude, longitude, RW.University
        ),
        "city_center": nearest_reference(
            graph, latitude, longitude, RW.CityCenter
        ),
        "ontology_triples": len(graph),
        "metro_reference_count": len(set(
            graph.subjects(RDF.type, RW.MetroStation)
        )),
        "university_reference_count": len(set(
            graph.subjects(RDF.type, RW.University)
        )),
        "distance_method": "straight_line_haversine",
        "coordinate_origin": "user_selected",
        "reference_coordinates_verified": False
    }
