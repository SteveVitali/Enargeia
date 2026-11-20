from pathlib import Path
import contextlib,sys,traceback,io,json
root=Path.cwd()
sys.path.insert(0,str(root/'docs/build/planning/v09/admin01a-split'))
import check_accounts,check_envelopes
rows=[]
def record(label,invoke):
    try:invoke()
    except (KeyError,IndexError,ValueError) as error:
        frame=traceback.extract_tb(error.__traceback__)[-1]
        rows.append([label,frame.name,frame.lineno,str(error)])
        return label
    raise AssertionError(f'Control survived: {label}')
for m,run in [(check_accounts,check_accounts.main),(check_envelopes,check_envelopes.run)]:
    m.reject=record
    with contextlib.redirect_stdout(io.StringIO()):
        run()
    print(json.dumps({m.__name__:rows}))
    rows.clear()
