import json
import shutil
import subprocess
from pathlib import Path
import pytest


def test_selector_state_rejects_foreign_ids_and_bad_values():
    node=shutil.which('node')
    if not node: pytest.skip('Node is required for JavaScript unit tests')
    source=(Path(__file__).resolve().parents[1]/'src/pickone/template/selector.html').read_text(encoding='utf-8')
    validation=source.split('function validatedState(value){',1)[1].split('try { state =',1)[0]
    js="const assert=require('assert'); var byUid={1:{},2:{}}; function validatedState(value){"+validation
    js+="""
assert.deepStrictEqual(validatedState({'1':{s:1,r:5,m:'ok'}}),{'1':{s:1,r:5,m:'ok'}});
for(const bad of [null,[],{'9':{s:1}},{'1':{r:99}},{'1':{m:[]}},JSON.parse('{"__proto__":{"s":1}}')]){
  assert.throws(()=>validatedState(bad));
}
"""
    subprocess.run([node,'-e',js],check=True,capture_output=True,text=True)
