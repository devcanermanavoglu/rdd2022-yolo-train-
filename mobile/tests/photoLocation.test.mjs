// Çalıştır: node tests/photoLocation.test.mjs
import assert from 'node:assert';

import { photoLocation as p } from '../src/photoLocation.js';

assert.deepEqual(p({GPSLatitude:41.1,GPSLongitude:29.2}),{latitude:41.1,longitude:29.2});
assert.deepEqual(p({GPSLatitude:'33.8',GPSLatitudeRef:'S',GPSLongitude:70,GPSLongitudeRef:'W'}),{latitude:-33.8,longitude:-70});
assert.deepEqual(p({GPSLatitude:-33,GPSLatitudeRef:'S',GPSLongitude:1}),{latitude:-33,longitude:1});
for(const e of [null,undefined,{},{GPSLatitude:0,GPSLongitude:0},{GPSLatitude:95,GPSLongitude:1},{GPSLatitude:'',GPSLongitude:''},{GPSLatitude:41}]) assert.equal(p(e),null);
console.log('exif ok')
