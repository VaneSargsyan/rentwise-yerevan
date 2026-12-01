"""Local educational RDF graph of the active WSE dataset."""

import re
from decimal import Decimal

from rdflib import Literal, Namespace
from rdflib.namespace import RDF, RDFS, OWL, XSD

from .rental_ontology import (
    RW,
    DATA,
    build_ontology
)

from ..datasets.wse_active_dataset import (
    get_active_context,
    get_active_dataset
)

from ..analytics.wse_price_index import (
    calculate_price_indexes,
    district_value_context
)

WSE = Namespace("urn:rentwise:yerevan:wse:")


def build_active_ontology():

    context = get_active_context()
    dataset = get_active_dataset()

    receipt = dataset["dataset_sha256"]

    if receipt != context["authorization"]["dataset_sha256"]:
        raise ValueError("Dataset mismatch")

    graph = build_ontology(include_examples=False)

    graph.bind("wse", WSE)

    graph.add((WSE.DatasetSnapshot, RDF.type, OWL.Class))

    graph.add((WSE.member, RDF.type, OWL.ObjectProperty))
    graph.add((WSE.member, RDFS.domain, WSE.DatasetSnapshot))
    graph.add((WSE.member, RDFS.range, RW.RentalListing))

    for name in (
        "source",
        "listingId",
        "datasetSHA256",
        "observedAt",
        "availabilityStatus",
        "geographicStatus"
    ):
        graph.add((
            WSE[name],
            RDF.type,
            OWL.DatatypeProperty
        ))

    snapshot = WSE["dataset:" + receipt]

    graph.add((snapshot, RDF.type, WSE.DatasetSnapshot))

    graph.add((
        snapshot,
        WSE.datasetSHA256,
        Literal(receipt)
    ))

    graph.add((
        snapshot,
        WSE.source,
        Literal("WSE.AM")
    ))

    districts = {
        str(graph.value(node, RDFS.label)): node
        for node in graph.subjects(
            RDF.type,
            RW.AdministrativeDistrict
        )
    }

    indexes = calculate_price_indexes(dataset)

    graph.add((WSE.DistrictValueAssessment, RDF.type, OWL.Class))

    graph.add((WSE.hasBaselineAssessment, RDF.type, OWL.ObjectProperty))
    graph.add((WSE.hasBaselineAssessment, RDFS.domain, RW.AdministrativeDistrict))
    graph.add((WSE.hasBaselineAssessment, RDFS.range, WSE.DistrictValueAssessment))

    graph.add((WSE.assignedTier, RDF.type, OWL.ObjectProperty))
    graph.add((WSE.assignedTier, RDFS.domain, WSE.DistrictValueAssessment))
    graph.add((WSE.assignedTier, RDFS.range, RW.ValueTier))

    for name, datatype in (
        ("priceIndex", XSD.decimal),
        ("baselineAMDPerSqm", XSD.decimal),
        ("sampleCount", XSD.nonNegativeInteger)
    ):
        graph.add((WSE[name], RDF.type, OWL.DatatypeProperty))
        graph.add((WSE[name], RDFS.domain, WSE.DistrictValueAssessment))
        graph.add((WSE[name], RDFS.range, datatype))

    for tier in (
        "premium",
        "standard",
        "below_baseline",
        "low_cost",
        "unassessed"
    ):
        resource = WSE["tier:" + tier]

        graph.add((resource, RDF.type, RW.ValueTier))
        graph.add((resource, RDFS.label, Literal(tier)))
        graph.add((resource, RW.hypothesisOnly, Literal(True)))
        graph.add((
            resource,
            RW.marketCalibrationStatus,
            Literal("not_calibrated")
        ))

    for label, district_resource in districts.items():

        value = district_value_context(indexes, label)

        assessment = WSE[
            "assessment:" + receipt + ":" +
            str(district_resource).split(":")[-1]
        ]

        tier = WSE["tier:" + value["value_tier"]]

        graph.add((assessment, RDF.type, WSE.DistrictValueAssessment))

        graph.add((
            district_resource,
            WSE.hasBaselineAssessment,
            assessment
        ))

        graph.add((assessment, WSE.assignedTier, tier))

        graph.add((
            assessment,
            WSE.datasetSHA256,
            Literal(receipt)
        ))

        graph.add((
            assessment,
            WSE.sampleCount,
            Literal(value["observations"], datatype=XSD.nonNegativeInteger)
        ))

        graph.add((
            assessment,
            WSE.baselineAMDPerSqm,
            Literal(value["baseline_amd_per_sqm"], datatype=XSD.decimal)
        ))

        if value["price_index"] is not None:
            graph.add((
                assessment,
                WSE.priceIndex,
                Literal(str(value["price_index"]), datatype=XSD.decimal)
            ))

    seen = set()

    for item in dataset["listings"]:

        sid = str(item["listing_id"])

        if (
            not re.fullmatch(r"[1-9][0-9]*", sid)
            or sid in seen
        ):
            raise ValueError("Invalid listing identity")

        seen.add(sid)

        listing = WSE["listing:" + receipt + ":" + sid]

        apartment = WSE["apartment-description:" + receipt + ":" + sid]

        district = districts[item["district"]]

        graph.add((listing, RDF.type, RW.RentalListing))
        graph.add((apartment, RDF.type, RW.Apartment))

        graph.add((snapshot, WSE.member, listing))

        graph.add((
            listing,
            RW.describesApartment,
            apartment
        ))

        graph.add((
            listing,
            WSE.listingId,
            Literal(sid)
        ))

        graph.add((
            listing,
            WSE.source,
            Literal("WSE.AM")
        ))

        graph.add((
            listing,
            WSE.observedAt,
            Literal(str(item["collected_at"]))
        ))

        graph.add((
            listing,
            WSE.availabilityStatus,
            Literal("unverified")
        ))

        graph.add((
            listing,
            RW.monthlyRentAMD,
            Literal(
                str(item["monthly_rent_amd"]),
                datatype=XSD.decimal
            )
        ))

        graph.add((
            apartment,
            RW.locatedInDistrict,
            district
        ))

        for field, predicate, datatype in (
            ("area_sqm", RW.areaSqm, XSD.decimal),
            ("rooms", RW.rooms, XSD.positiveInteger),
            ("floor", RW.floor, XSD.nonNegativeInteger),
            ("total_floors", RW.totalFloors, XSD.positiveInteger)
        ):
            value = Decimal(str(item[field]))

            if not value.is_finite():
                raise ValueError("Invalid numeric value")

            if datatype in (
                XSD.positiveInteger,
                XSD.nonNegativeInteger
            ):
                if value != value.to_integral_value():
                    raise ValueError("Expected integer")

                value = int(value)

                if datatype == XSD.positiveInteger and value <= 0:
                    raise ValueError("Expected positive integer")

                if datatype == XSD.nonNegativeInteger and value < 0:
                    raise ValueError("Expected non-negative integer")

            else:
                value = format(value, "f")

            graph.add((
                apartment,
                predicate,
                Literal(value, datatype=datatype)
            ))

        graph.add((
            apartment,
            RW.identityStatus,
            Literal("unverified")
        ))

        graph.add((
            apartment,
            WSE.geographicStatus,
            Literal("missing_apartment_coordinates")
        ))

        graph.add((
            apartment,
            RW.hasValueTier,
            DATA.UnassessedLocationTier
        ))

    if len(seen) != dataset["total"]:
        raise ValueError("Graph membership mismatch")

    if get_active_context() != context:
        raise PermissionError("Active context changed")

    return graph
