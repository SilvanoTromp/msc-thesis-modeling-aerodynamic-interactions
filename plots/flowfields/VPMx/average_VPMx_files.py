# trace generated using paraview version 6.2.0
#import paraview
#paraview.compatibility.major = 6
#paraview.compatibility.minor = 2

#### import the simple module from the paraview
from paraview.simple import *
#### disable automatic camera reset on 'Show'
paraview.simple._DisableFirstRenderCameraReset()

# find source
qcrit_step_8000vtk = FindSource('qcrit_step_8000.vtk*')

# create a new 'Temporal Statistics'
temporalStatistics1 = TemporalStatistics(registrationName='TemporalStatistics1', Input=qcrit_step_8000vtk)

# Properties modified on temporalStatistics1
temporalStatistics1.Set(
    ComputeMinimum=0,
    ComputeMaximum=0,
    ComputeStandardDeviation=0,
)

# get active view
renderView1 = GetActiveViewOrCreate('RenderView')

# show data in view
temporalStatistics1Display = Show(temporalStatistics1, renderView1, 'UniformGridRepresentation')

# trace defaults for the display properties.
temporalStatistics1Display.Representation = 'Outline'

# hide data in view
Hide(qcrit_step_8000vtk, renderView1)

# update the view to ensure updated data information
renderView1.Update()

# create a new 'Slice'
slice1 = Slice(registrationName='Slice1', Input=temporalStatistics1)

# toggle interactive widget visibility (only when running from the GUI)
HideInteractiveWidgets(proxy=slice1.SliceType)

# Properties modified on slice1.SliceType
slice1.SliceType.Origin = [0.4192, 0.5549985, -0.15000035]

# show data in view
slice1Display = Show(slice1, renderView1, 'GeometryRepresentation')

# trace defaults for the display properties.
slice1Display.Representation = 'Surface'

# update the view to ensure updated data information
renderView1.Update()

# set scalar coloring
ColorBy(slice1Display, ('POINTS', 'velocity_average', 'Magnitude'))

# rescale color and/or opacity maps used to include current data range
slice1Display.RescaleTransferFunctionToDataRange(True, False)

# show color bar/color legend
slice1Display.SetScalarBarVisibility(renderView1, True)

# get color transfer function/color map for 'velocity_average'
velocity_averageLUT = GetColorTransferFunction('velocity_average')
velocity_averageLUT.Set(
    RGBPoints=GenerateRGBPoints(
        preset_name='Fast',
        range_min=0.23714409358712973,
        range_max=23.492092774274166,
    ),
    ScalarRangeInitialized=1.0,
)

# get opacity transfer function/opacity map for 'velocity_average'
velocity_averagePWF = GetOpacityTransferFunction('velocity_average')
velocity_averagePWF.Set(
    Points=[0.23714409358712973, 0.0, 0.5, 0.0, 23.492092774274166, 1.0, 0.5, 0.0],
    ScalarRangeInitialized=1,
)

# get 2D transfer function for 'velocity_average'
velocity_averageTF2D = GetTransferFunction2D('velocity_average')
velocity_averageTF2D.Set(
    ScalarRangeInitialized=1,
    Range=[1.9559315615724575, 43.29545941152843, 0.0, 1.0],
)

# hide data in view
Hide(temporalStatistics1, renderView1)

# rescale color and/or opacity maps used to exactly fit the current data range
slice1Display.RescaleTransferFunctionToDataRange(False, True)

#================================================================
# addendum: following script captures some of the application
# state to faithfully reproduce the visualization during playback
#================================================================

# get layout
layout1 = GetLayout()

#--------------------------------
# saving layout sizes for layouts

# layout/tab size in pixels
layout1.SetSize(1054, 780)

#-----------------------------------
# saving camera placements for views

# current camera placement for renderView1
renderView1.Set(
    CameraPosition=[2.809342865960223, 0.554998517036438, -0.15000034868717194],
    CameraFocalPoint=[0.8499985337257385, 0.554998517036438, -0.15000034868717194],
    CameraViewUp=[0.0, 0.0, 1.0],
    CameraParallelScale=1.5915460806335004,
)


##--------------------------------------------
## You may need to add some code at the end of this python script depending on your usage, eg:
#
## Render all views to see them appears
# RenderAllViews()
#
## Interact with the view, usefull when running from pvpython
# Interact()
#
## Save a screenshot of the active view
# SaveScreenshot("path/to/screenshot.png")
#
## Save a screenshot of a layout (multiple splitted view)
# SaveScreenshot("path/to/screenshot.png", GetLayout())
#
## Save all "Extractors" from the pipeline browser
# SaveExtracts()
#
## Save a animation of the current active view
# SaveAnimation()
#
## Please refer to the documentation of paraview.simple
## https://www.paraview.org/paraview-docs/nightly/python/
##--------------------------------------------