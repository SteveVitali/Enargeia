from pathlib import Path
import os
r=Path(os.environ['REVIEW_ROOT'])
src=(r/'source.py').read_text()
old="assert any(m in text for m in ('full HTTP envelope differs for','full HTTP source identity differs')), (label,text)"
new="""frame=sys._getframe(1).f_locals
            stage=original.STAGES[frame['index']]
            key=frame['key']
            if label=='unknown extension omitted':
                required='O208 full HTTP envelope differs for '+frame['ids'][-1]
            elif fn is original.consumer_bindings or fn is original.semantic_registration:
                required=f'{stage} full HTTP source identity differs'
            else:
                required=f'{stage} full HTTP envelope differs for {key}'
            assert text==required,(label,text,required)"""
assert src.count(old)==1
(r/'source-exact.py').write_text(src.replace(old,new))

