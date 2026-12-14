import io
import json
import struct
from pathlib import Path
import sys
import pytest
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from pickone.scanner import scan, Item, file_digest
from pickone.recovery import *
from pickone.preview import PreviewResult
from pickone.builder import build_gallery, TargetSizeError
from pickone.rawpreview import _largest_jpeg_stream


def photos(root, names=('b.jpg','c.jpg')):
    root.mkdir(parents=True, exist_ok=True)
    for i,name in enumerate(names): Image.new('RGB',(32,32),(i*50,20,30)).save(root/name)
    return scan([str(root)])


def test_uid_shift_and_hash_identity(tmp_path):
    items=photos(tmp_path); choice=items[1]
    result={'app':'pickone','v':2,'gallery_id':'a'*32,'selected':[{'u':choice.uid,'d':choice.display,'h':file_digest(choice.path)}]}
    session=RecoverySession();session.add(parse_json_result(json.dumps(result)))
    photos(tmp_path,('a.jpg',))
    matched,missing=session.match({i.uid:i for i in scan([str(tmp_path)])})
    assert not missing and matched[0].item.display=='c.jpg'
    Path(choice.path).write_bytes(b'changed')
    assert session.match({i.uid:i for i in scan([str(tmp_path)])})[0]==[]


def test_legacy_uid_not_trusted_and_ambiguous_stem_rejected():
    session=RecoverySession();session.add(ParseResult(entries=[Entry('c.jpg',2)]))
    mapping={1:Item(1,'a.jpg','a'),2:Item(2,'b.jpg','b'),3:Item(3,'c.jpg','c')}
    assert session.match(mapping)[0][0].item.uid==3
    session=RecoverySession();session.add(ParseResult(entries=[Entry('x.cr3')]))
    assert session.match({1:Item(1,'x.jpg','a'),2:Item(2,'x.png','b')})[0]==[]


def test_mixed_gallery_results_rejected():
    s=RecoverySession();s.add(ParseResult(gallery_id='a'*32))
    with pytest.raises(ValueError):s.add(ParseResult(gallery_id='b'*32))


@pytest.mark.parametrize('text',['{broken','{"selected": [{"u":1}]}','{"selected":[],"part":[0,999999999]}','{"app":"other","selected":[]}','{"v":2,"selected":[]}'])
def test_corrupt_json_not_reinterpreted_as_text(text):
    with pytest.raises(ValueError):parse_any(text)


def test_output_escape_injection_collision_and_cap(tmp_path):
    items=photos(tmp_path/'in');pv=PreviewResult(thumbs={i.uid:'data:image/webp;base64,x' for i in items})
    out=tmp_path/'out'
    title='../</title><script>alert(1)</script>{{DATA_JSON}}'
    record=build_gallery(items,pv,title,0,'',str(out))[0]
    path=Path(record['html'])
    assert path.parent==out and '<script>alert(1)</script>' not in path.read_text(encoding='utf-8')
    original=path.read_bytes()
    second=build_gallery(items,pv,title,0,'',str(out))[0]
    assert second['html']!=record['html'] and path.read_bytes()==original
    data=json.loads(original.decode().split('id="pickone-data" type="application/json">')[1].split('</script>')[0])
    assert data['title']==title and data['items'][0]['h']==file_digest(items[0].path)
    assert len(data['gallery_id'])==32
    with pytest.raises(TargetSizeError):build_gallery(items,pv,'too-small',0,'',str(out),target_bytes=100)
    assert not (out/'too-small.html').exists()
    with pytest.raises(ValueError):build_gallery(items,PreviewResult(),'empty',0,'',str(out))


def test_copy_rechecks_changed_original_and_preserves_existing(tmp_path):
    items=photos(tmp_path/'src'); item=items[0]
    entry=Entry(item.display,item.uid,3,'note',file_digest(item.path))
    dest=tmp_path/'out'
    report=copy_selected([Match(item,entry)],str(dest),True)
    assert report['success']==1
    first=(dest/item.display).read_bytes()
    report=copy_selected([Match(item,entry)],str(dest),True)
    assert report['success']==1 and (dest/item.display).read_bytes()==first
    assert (dest/'_셀렉결과_2.txt').exists()
    Path(item.path).write_bytes(b'mutated')
    report=copy_selected([Match(item,entry)],str(dest))
    assert report['success']==0 and report['failed']


def jpeg(size,color):
    b=io.BytesIO();Image.new('RGB',size,color).save(b,'JPEG');return b.getvalue()


def test_nested_thumbnail_jpeg_and_largest_pixel_area():
    outer=jpeg((100,80),'red');inner=jpeg((8,8),'blue')
    embedded=outer[:2]+b'\xff\xe1'+struct.pack('>H',len(inner)+2)+inner+outer[2:]
    assert _largest_jpeg_stream(embedded)==embedded
    # Larger byte count does not mean higher resolution.
    padded=inner[:2]+b'\xff\xe2'+struct.pack('>H',50002)+b'x'*50000+inner[2:]
    best=_largest_jpeg_stream(padded+embedded)
    with Image.open(io.BytesIO(best)) as image: assert image.size==(100,80)
    assert _largest_jpeg_stream(outer[:-2]) is None


def test_package_retry_or_fail_writes_no_oversize(tmp_path,monkeypatch):
    import pickone.packaging as packaging
    items=photos(tmp_path/'src');calls=[]
    monkeypatch.setattr(packaging,'fit_to_target',lambda *x:{'quality':95,'thumb_px':600,'large_px':1400})
    def preview(items,**kwargs):
        calls.append(kwargs['quality'])
        return PreviewResult(thumbs={i.uid:'x'*(100000 if kwargs['quality']>55 else 1000) for i in items})
    monkeypatch.setattr(packaging,'generate_previews',preview)
    cfg={'target_bytes':100000,'title':'test','goal':0,'notice':'','out_dir':str(tmp_path/'out')}
    files=packaging.package_gallery(items,cfg)
    assert files[0]['bytes']<=100000 and len(calls)>1
    cfg['target_bytes']=100
    with pytest.raises(TargetSizeError):packaging.package_gallery(items,cfg)
    assert len(list((tmp_path/'out').glob('*.html')))==1


def test_legacy_cannot_override_verified_result():
    s=RecoverySession();s.add(ParseResult(entries=[Entry('x.jpg')]))
    with pytest.raises(ValueError):s.add(ParseResult(gallery_id='a'*32))
