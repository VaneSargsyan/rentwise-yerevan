"""Entirely invented explorer fixture using the existing ontology generation path."""
from decimal import Decimal
from rdflib import Literal
from rdflib.namespace import RDF, RDFS, XSD
from .rental_ontology import RW, DATA, EXAMPLE, build_schema_graph, district_uri, reference_uri
from ..datasets.geography import haversine_km

FIXTURE_VERSION='1.0.0'


def build_explorer_graph():
    graph=build_schema_graph()
    def entity(node,class_,labels):
        graph.add((node,RDF.type,class_));graph.add((node,RW.isSynthetic,Literal(True)))
        for language,label in labels.items():graph.add((node,RDFS.label,Literal(label,lang=language)))
    def location(node,key,latitude,longitude):
        loc=EXAMPLE['location-'+key]
        graph.add((node,RW.hasLocation,loc));graph.add((loc,RDF.type,RW.GeographicLocation))
        graph.add((loc,RW.coordinateStatus,Literal('synthetic')))
        for predicate,value in ((RW.latitude,latitude),(RW.longitude,longitude)):
            graph.add((loc,predicate,Literal(str(value),datatype=XSD.decimal)))
        return loc
    targets=[('metro',RW.MetroStation,(10.5,20.5),{'hy':'Հորինված մետրո Ա','en':'Invented metro A','ru':'Вымышленное метро А'}),
             ('university',RW.University,(10.6,20.6),{'hy':'Հորինված համալսարան Ա','en':'Invented university A','ru':'Вымышленный университет А'}),
             ('center',RW.CityCenter,(10.7,20.7),{'hy':'Հորինված կենտրոն Ա','en':'Invented center A','ru':'Вымышленный центр А'})]
    for key,class_,coords,labels in targets:
        node=reference_uri('local:explorer:'+key);entity(node,class_,labels)
        graph.add((node,RW.localReferenceId,Literal('local:explorer:'+key)))
        graph.add((node,RW.identityStatus,Literal('synthetic')))
        location(node,key,*coords)
    for suffix,district in (('A','arabkir'),('B','kentron')):
        apartment=EXAMPLE['ExplorerApartment'+suffix];listing=EXAMPLE['ExplorerListing'+suffix]
        entity(apartment,RW.Apartment,{'hy':'Հորինված բնակարան '+suffix,'en':'Invented apartment '+suffix,'ru':'Вымышленная квартира '+suffix})
        graph.add((listing,RDF.type,RW.RentalListing));graph.add((listing,RW.isSynthetic,Literal(True)))
        graph.add((listing,RW.describesApartment,apartment))
        graph.add((apartment,RW.locatedInDistrict,district_uri(district)))
        if suffix=='B':continue  # No coordinates/amenities/tier invented for this missing-data example.
        origin=location(apartment,'apartment-a',10.5,20.5)
        graph.add((apartment,RW.hasValueTier,DATA.UnassessedLocationTier))
        for key,_,coords,_ in targets:
            target=reference_uri('local:explorer:'+key)
            if key in ('metro','university'):
                graph.add((apartment,RW.nearestMetro if key=='metro' else RW.nearestUniversity,target))
            observation=EXAMPLE['ExplorerProximity-'+key]
            graph.add((apartment,RW.hasProximityObservation,observation))
            graph.add((observation,RDF.type,RW.ProximityObservation));graph.add((observation,RW.isSynthetic,Literal(True)))
            for predicate,value in ((RW.proximityTarget,target),(RW.usesOriginLocation,origin),
                                    (RW.usesTargetLocation,EXAMPLE['location-'+key])):
                graph.add((observation,predicate,value))
            distance=Decimal(str(round(haversine_km(10.5,20.5,*coords),3)))
            graph.add((observation,RW.straightLineDistanceKm,Literal(distance,datatype=XSD.decimal)))
            graph.add((observation,RW.distanceMethod,Literal('Haversine straight-line')))
            graph.add((observation,RW.earthRadiusKm,Literal('6371.0',datatype=XSD.decimal)))
            graph.add((observation,RW.distanceRoundingDecimals,Literal(3,datatype=XSD.nonNegativeInteger)))
            graph.add((observation,RW.inputAccuracy,Literal('synthetic_coordinates_not_real_measurements')))
    return graph
