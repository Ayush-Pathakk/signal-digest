import test from 'node:test';import assert from 'node:assert/strict';
import {routeFromHash,storiesForRoute} from '../src/digest.js';
import {resolveTheme} from '../src/theme.js';
test('public landing and reader routes preserve existing public news',()=>{
 assert.equal(routeFromHash('').key,'landing');
 for(const k of ['login','signup','reader','onboarding','privacy'])assert.equal(routeFromHash('#'+k).key,k);
 assert.equal(routeFromHash('#home').key,'home');assert.equal(routeFromHash('#story-memory').key,'story-memory');
 assert.deepEqual(storiesForRoute([{}],routeFromHash('#reader')),[]);
});
test('reader theme honors stored preference and default system mode',()=>{
 assert.equal(resolveTheme({getItem:()=> 'dark'},{matches:false}),'dark');
 assert.equal(resolveTheme({getItem:()=> null},{matches:true}),'dark');
 assert.equal(resolveTheme({getItem:()=> {throw new Error('unavailable')}},{matches:false}),'light');
});
