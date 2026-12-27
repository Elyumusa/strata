import {cluster} from "./analysis.ts"
import {parseGeology,contains} from "./geology.ts"
import assert from "node:assert/strict"
const pts=[[28,-13],[28.01,-13],[28.02,-13],[29,-13],[29.01,-13],[29.02,-13],[30,-13]]
assert.deepEqual(cluster(pts,1.2,3),[1,1,1,2,2,2,0])
assert.deepEqual(cluster([],1,3),[])
assert.deepEqual(cluster(pts,0.1,3),pts.map(()=>0))
const square=(a,b)=>[[a,a],[b,a],[b,b],[a,b],[a,a]]
const u={name:"test",rings:[square(0,4),square(1,3)]}
assert(contains(u,[.5,.5]))
assert(!contains(u,[2,2]))
assert.throws(()=>parseGeology({type:"FeatureCollection",features:[]}))
console.log("Spatial algorithm checks passed")
