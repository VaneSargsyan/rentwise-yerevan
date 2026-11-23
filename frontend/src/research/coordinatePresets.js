// Curated examples from backend/app/datasets/synthetic_coordinate_valuation.py
// POINTS and scripts/preview_coordinate_valuation.py. No geometry or proof copied.
// This is not a public authoritative registry. See the Step 5 documentation.
export const coordinatePresets=Object.freeze([
 {id:'interior',label:'cvInterior',latitude:10.5,longitude:20.5},
 {id:'university',label:'cvUniversityPoint',latitude:12.5,longitude:20.5},
 {id:'beta',label:'cvBetaPoint',latitude:10.5,longitude:25},
 {id:'disconnected',label:'cvDisconnected',latitude:16.5,longitude:20.5},
 {id:'boundary',label:'cvBoundaryPoint',latitude:10.5,longitude:24},
 {id:'hole',label:'cvHolePoint',latitude:11.5,longitude:21.5},
 {id:'outside',label:'cvOutsidePoint',latitude:15,longitude:25},
 {id:'missing-provenance',label:'cvNoProvenancePoint',latitude:10.7,longitude:20.7},
].map(Object.freeze));
