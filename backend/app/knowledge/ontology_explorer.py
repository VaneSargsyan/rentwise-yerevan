"""Small read-only projection over the existing fixed synthetic SPARQL facade."""
import hashlib
import json
from functools import lru_cache
from rdflib import Literal
from rdflib.namespace import RDFS
from rdflib.plugins.sparql import prepareQuery
from .rental_ontology import RW, DISTRICT_SLUGS, turtle_bytes
from .rental_queries import OntologyQueries
from .synthetic_ontology import build_explorer_graph

CATEGORIES=('apartment','district','metro','university','city_center','value_tier')
RELATIONS=('locatedInDistrict','nearestMetro','nearestUniversity','nearbyAmenity','hasValueTier','hasProximityObservation')
CLASS_MAP={RW.Apartment:('apartment','apartment'),RW.AdministrativeDistrict:('district','district'),
           RW.MetroStation:('metro','metro'),RW.University:('university','university'),
           RW.CityCenter:('city_center','center'),RW.ValueTier:('value_tier','tier')}
LIMITATIONS=['invented_entities_and_coordinates','district_assignment_is_synthetic',
              'straight_line_not_travel','uncalibrated_value_tiers','real_references_not_loaded']
CATALOG='''SELECT ?entity ?type ?label WHERE {
 VALUES ?type {rw:Apartment rw:AdministrativeDistrict rw:MetroStation rw:University rw:CityCenter rw:ValueTier}
 ?entity a ?type; rdfs:label ?label .
} ORDER BY STR(?entity) LANG(?label) STR(?label)'''


@lru_cache(maxsize=1)
def _catalog_query():
    return prepareQuery(CATALOG,initNs={'rw':RW,'rdfs':RDFS})


class OntologyExplorer:
    def __init__(self):
        # No caller-supplied graph/path/URL; graph and query snapshot stay owned here.
        graph=build_explorer_graph();queries=OntologyQueries(graph)
        self._sha=hashlib.sha256(turtle_bytes(graph)).hexdigest()
        index={}
        for row in graph.query(_catalog_query()):
            uri=str(row.entity);category,prefix=CLASS_MAP[row.type]
            if category=='district':token=str(graph.value(row.entity,RW.districtSlug))
            elif category=='apartment':token=uri.split('ExplorerApartment')[-1].lower()
            elif category=='value_tier':token=uri.rsplit(':',1)[-1]
            else:token='demo'  # Public ID for the single explicitly invented resource per amenity type.
            if uri not in index:
                status=str(graph.value(graph.value(row.entity,RW.hasLocation),RW.coordinateStatus)) if graph.value(row.entity,RW.hasLocation) else ('unavailable' if category=='apartment' else 'not_applicable')
                index[uri]=dict(id=prefix+':'+token,type=category,labels={},coordinate_status=status,
                                hypothesis_only=graph.value(row.entity,RW.hypothesisOnly)==Literal(True),relationships=[])
            language=row.label.language or 'en'
            if language in ('hy','en','ru'):index[uri]['labels'][language]=str(row.label)
        if len(index)>40 or len({v['id'] for v in index.values()})!=len(index):
            raise ValueError('Invalid bounded fixture')
        def edge(apartment,relation,target,**metadata):
            source=index[apartment];destination=index[target]
            item=dict(type=relation,path=[relation],target_id=destination['id'],target_type=destination['type'],
                      target_labels=destination['labels'],distance_km=None,unit=None,method=None)
            item.update(metadata)
            if item not in source['relationships']:source['relationships'].append(item)
        # Existing prepared queries produce the relationships; labels come from RDF.
        for slug in DISTRICT_SLUGS:
            for row in queries.run('apartments',district=slug)['rows']:
                edge(row['apartment']['value'],'locatedInDistrict',row['district']['value'])
        for operation in ('metro','universities'):
            for row in queries.run(operation)['rows']:
                edge(row['apartment']['value'],row['relation']['value'].rsplit(':',1)[-1],row['amenity']['value'])
        for row in queries.run('tiers')['rows']:
            edge(row['apartment']['value'],'hasValueTier',row['tier']['value'])
        for row in queries.run('distances')['rows']:
            edge(row['apartment']['value'],'hasProximityObservation',row['target']['value'],
                 path=['hasProximityObservation','proximityTarget'],distance_km=float(row['distance']['value']),
                 unit=row['unit']['value'],method=row['method']['value'])
        for entity in index.values():
            entity['relationships'].sort(key=lambda r:(r['type'],r['target_id']))
        # Store a canonical JSON projection, not a mutable shared RDF graph/DTO.
        self._entities=json.dumps(sorted(index.values(),key=lambda r:r['id']),ensure_ascii=False,sort_keys=True)

    def explore(self,filters):
        entities=json.loads(self._entities)
        entities=[e for e in entities if (filters.category=='all' or e['type']==filters.category)
                  and (filters.entity_id is None or e['id']==filters.entity_id)]
        if filters.relationship!='all':
            for entity in entities:
                entity['relationships']=[r for r in entity['relationships'] if r['type']==filters.relationship]
        total=len(entities);entities=entities[:filters.limit]
        return dict(graph_sha256=self._sha,filters=filters,categories=list(CATEGORIES),relationship_types=list(RELATIONS),
            entities=entities,returned_count=len(entities),total_count=total,truncated=len(entities)<total,
            outcome='ready' if entities else 'empty',limitations=LIMITATIONS[:])
