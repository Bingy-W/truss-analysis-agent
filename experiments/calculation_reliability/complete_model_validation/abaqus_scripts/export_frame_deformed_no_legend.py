from abaqus import session
from abaqusConstants import *
from driverUtils import executeOnCaeStartup
import visualization

executeOnCaeStartup()

ODB_PATH = r"E:\agent\experiments\calculation_reliability\complete_model_validation\abaqus_work\Frame_8story_4bay_Analysis.odb"
OUT_STEM = r"E:\agent\outputs\paper_figures\abaqus_frame_deformed_no_legend"

odb = session.openOdb(name=ODB_PATH)
viewport = session.Viewport(name="Frame deformed no legend", origin=(0, 0), width=180, height=78)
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

try:
    viewport.viewportAnnotationOptions.setValues(
        legend=OFF,
        title=OFF,
        state=OFF,
        triad=OFF,
        compass=OFF,
    )
except TypeError:
    viewport.viewportAnnotationOptions.setValues(
        legend=OFF,
        title=OFF,
        state=OFF,
        triad=OFF,
    )

session.graphicsOptions.setValues(backgroundStyle=SOLID, backgroundColor="#FFFFFF")
session.printOptions.setValues(vpDecorations=OFF, vpBackground=OFF, rendition=COLOR)
session.pngOptions.setValues(imageSize=(2200, 900))
session.printToFile(fileName=OUT_STEM, format=PNG, canvasObjects=(viewport,))

odb.close()
print("exported", OUT_STEM + ".png")
