"""Fixed SPARQL queries for local educational WSE analysis."""

from .wse_active_ontology import build_active_ontology

PREFIXES = """
PREFIX rw: <urn:rentwise:yerevan:ontology:>
PREFIX wse: <urn:rentwise:yerevan:wse:>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""

DISTRICT_STATISTICS = PREFIXES + """
SELECT
    ?district
    (COUNT(?listing) AS ?observations)
    (AVG(?rent) AS ?averageRent)
    (MIN(?rent) AS ?minimumRent)
    (MAX(?rent) AS ?maximumRent)
WHERE {
    ?listing a rw:RentalListing ;
        rw:describesApartment ?apartment ;
        rw:monthlyRentAMD ?rent ;
        wse:source "WSE.AM" .

    ?apartment rw:locatedInDistrict ?districtResource .

    ?districtResource rdfs:label ?district .
}
GROUP BY ?district
ORDER BY DESC(?averageRent)
"""

LISTING_COUNT = PREFIXES + """
SELECT (COUNT(?listing) AS ?total)
WHERE {
    ?listing a rw:RentalListing ;
        wse:source "WSE.AM" .
}
"""


def district_statistics(graph):

    return [
        {
            "district": str(row.district),
            "observations": int(row.observations),
            "average_rent_amd": round(float(row.averageRent), 2),
            "minimum_rent_amd": float(row.minimumRent),
            "maximum_rent_amd": float(row.maximumRent)
        }
        for row in graph.query(DISTRICT_STATISTICS)
    ]


def ontology_report():

    graph = build_active_ontology()

    total = int(
        next(iter(graph.query(LISTING_COUNT))).total
    )

    return {
        "source": "WSE.AM",
        "mode": "educational_experimental",
        "triple_count": len(graph),
        "real_listings": total,
        "district_statistics": district_statistics(graph),
        "validated_market_estimation": False
    }
