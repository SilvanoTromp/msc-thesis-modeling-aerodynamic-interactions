# trace generated using paraview version 6.2.0
#import paraview
#paraview.compatibility.major = 6
#paraview.compatibility.minor = 2

#### import the simple module from the paraview
from paraview.simple import *
#### disable automatic camera reset on 'Show'
paraview.simple._DisableFirstRenderCameraReset()

# find source
temporalStatistics1 = FindSource('TemporalStatistics1')

# create a new 'Clip'
clip1 = Clip(registrationName='Clip1', Input=temporalStatistics1)

# toggle interactive widget visibility (only when running from the GUI)
ShowInteractiveWidgets(proxy=clip1.ClipType)

# toggle interactive widget visibility (only when running from the GUI)
HideInteractiveWidgets(proxy=clip1.ClipType)

# find source
qcrit_step_8000vtk = FindSource('qcrit_step_8000.vtk*')

# Properties modified on clip1
clip1.ClipType = 'Box'

# Properties modified on clip1.ClipType
clip1.ClipType.Set(
    Position=[-0.6, 0.5, -0.15],
    Length=[2.8999971, 0.15, 0.35],
)

# get active view
renderView1 = GetActiveViewOrCreate('RenderView')

# show data in view
clip1Display = Show(clip1, renderView1, 'UnstructuredGridRepresentation')

# trace defaults for the display properties.
clip1Display.Representation = 'Surface'

# show color bar/color legend
clip1Display.SetScalarBarVisibility(renderView1, True)

# update the view to ensure updated data information
renderView1.Update()

# get color transfer function/color map for 'velocity_average'
velocity_averageLUT = GetColorTransferFunction('velocity_average')
velocity_averageLUT.Set(
    RGBPoints=[
        # scalar, red, green, blue
        0.5939742049497714, 0.05639999999999999, 0.05639999999999999, 0.47,
        7.196911543065761, 0.24300000000000013, 0.4603500000000004, 0.81,
        12.08004465401974, 0.3568143826543521, 0.7450246485363142, 0.954367702893722,
        17.222459169095163, 0.6882, 0.93, 0.9179099999999999,
        19.83417224726675, 0.8994959551205902, 0.944646394975174, 0.7686567142818399,
        23.2291450312421, 0.957107977357604, 0.8338185108985666, 0.5089156299842102,
        27.766569603367483, 0.9275207599610714, 0.6214389091739178, 0.31535705838676426,
        33.21147908991793, 0.8, 0.3520000000000001, 0.15999999999999998,
        39.07437028958373, 0.59, 0.07670000000000013, 0.11947499999999994,
    ],
    ScalarRangeInitialized=1.0,
)

# Rescale transfer function
velocity_averageLUT.RescaleTransferFunction(0.4658819007415868, 43.245905133013004)

# get opacity transfer function/opacity map for 'velocity_average'
velocity_averagePWF = GetOpacityTransferFunction('velocity_average')
velocity_averagePWF.Set(
    Points=[0.5939742049497714, 0.0, 0.5, 0.0, 39.07437028958373, 1.0, 0.5, 0.0],
    ScalarRangeInitialized=1,
)

# Rescale transfer function
velocity_averagePWF.RescaleTransferFunction(0.4658819007415868, 43.245905133013004)

# get 2D transfer function for 'velocity_average'
velocity_averageTF2D = GetTransferFunction2D('velocity_average')
velocity_averageTF2D.Set(
    ScalarRangeInitialized=1,
    Range=[0.4658819007415868, 43.245905133013004, 0.0, 1.0],
)

# hide data in view
Hide(temporalStatistics1, renderView1)

# create a new 'Slice'
slice1 = Slice(registrationName='Slice1', Input=clip1)

# toggle interactive widget visibility (only when running from the GUI)
HideInteractiveWidgets(proxy=slice1.SliceType)

# Properties modified on slice1.SliceType
slice1.SliceType.Origin = [0.4192, 0.575, 0.024999649999999998]

# show data in view
slice1Display = Show(slice1, renderView1, 'GeometryRepresentation')

# trace defaults for the display properties.
slice1Display.Representation = 'Surface'

# hide data in view
Hide(clip1, renderView1)

# show color bar/color legend
slice1Display.SetScalarBarVisibility(renderView1, True)

# update the view to ensure updated data information
renderView1.Update()

# rescale color and/or opacity maps used to exactly fit the current data range
slice1Display.RescaleTransferFunctionToDataRange(False, True)

# get color legend/bar for velocity_averageLUT in view renderView1
velocity_averageLUTColorBar = GetScalarBar(velocity_averageLUT, renderView1)
velocity_averageLUTColorBar.Set(
    WindowLocation='Any Location',
    Position=[0.6594333421760971, 0.04999999999999999],
    Title='Velocity [m/s]',
    ComponentTitle='Magnitude',
    TitleColor=[0.0, 0.0, 0.0],
    LabelColor=[0.0, 0.0, 0.0],
    ScalarBarLength=0.33000000000000024,
)

# change scalar bar placement
velocity_averageLUTColorBar.Position = [0.663885701926765, 0.04871794871794871]

# Properties modified on velocity_averageLUTColorBar
velocity_averageLUTColorBar.ComponentTitle = ''

#================================================================
# addendum: following script captures some of the application
# state to faithfully reproduce the visualization during playback
#================================================================

# get layout
layout1 = GetLayout()

#--------------------------------
# saving layout sizes for layouts

# layout/tab size in pixels
layout1.SetSize(1123, 780)

#-----------------------------------
# saving camera placements for views

# current camera placement for renderView1
renderView1.Set(
    InteractionMode='2D',
    CameraPosition=[1.1548259500550673, 0.575, 0.024999649999999998],
    CameraFocalPoint=[0.4192, 0.575, 0.024999649999999998],
    CameraViewUp=[0.0, 0.0, 1.0],
    CameraParallelScale=0.19039400594588712,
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