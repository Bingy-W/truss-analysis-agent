from abaqus import session
from abaqusConstants import *
from driverUtils import executeOnCaeStartup
import visualization


executeOnCaeStartup()

ODB_PATH = r"E:\agent\experiments\calculation_reliability\complete_model_validation\abaqus_work\Frame_8story_4bay_Analysis.odb"
OUT_STEM = r"E:\agent\outputs\paper_figures\abaqus_frame_viewport"

odb = session.openOdb(name=ODB_PATH)
viewport = session.Viewport(name="Frame validation viewport", origin=(0, 0), width=170, height=115)
viewport.setValues(displayedObject=odb)

viewport.odbDisplay.setPrimaryVariable(
    variableLabel="U",
    outputPosition=NODAL,
    refinement=(INVARIANT, "Magnitude"),
)
viewport.odbDisplay.display.setValues(plotState=(CONTOURS_ON_DEF,))
viewport.odbDisplay.commonOptions.setValues(visibleEdges=FEATURE)
viewport.odbDisplay.basicOptions.setValues(renderBeamProfiles=OFF)
viewport.view.fitView()
viewport.viewportAnnotationOptions.setValues(triad=OFF, title=OFF, state=OFF)

session.graphicsOptions.setValues(backgroundStyle=SOLID, backgroundColor="#FFFFFF")
session.printOptions.setValues(vpDecorations=OFF, vpBackground=OFF, rendition=COLOR)
session.pngOptions.setValues(imageSize=(1900, 1250))
session.printToFile(fileName=OUT_STEM, format=PNG, canvasObjects=(viewport,))

odb.close()
