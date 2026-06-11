from pathlib import Path

from odbAccess import openOdb


ROOT = Path(__file__).resolve().parents[1]
ODB_PATH = ROOT / "abaqus_work" / "Frame_8story_4bay_Analysis.odb"


odb = openOdb(path=str(ODB_PATH), readOnly=True)
try:
    step = list(odb.steps.values())[-1]
    frame = step.frames[-1]
    print("ODB:", ODB_PATH)
    print("FIELD OUTPUTS:")
    for name in sorted(frame.fieldOutputs.keys()):
        output = frame.fieldOutputs[name]
        print("%s\tvalues=%s" % (name, len(output.values)))
finally:
    odb.close()
