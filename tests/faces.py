# SPDX-License-Identifier: GPL-3.0-or-later
"""Faces that together have every element and attribute of the format."""
from facekit import part, watchface

PLACE = 'x="10" y="20" width="100" height="80" pivotX="0.5" pivotY="0.25" angle="30" alpha="200" scaleX="1.5" scaleY="0.5"'
MORE = f'{PLACE} name="n" renderMode="SOURCE" tintColor="#ffff8000" blendMode="SRC_OVER"'
SWEEP = 'startAngle="10" endAngle="350"'

SHAPES = watchface(f"""
<Group id="g" {MORE}>
 <Transform target="x" value="[SECOND]" mode="BY"><Animation duration="0.5" fps="15" repeat="0" interpolation="CUBIC_BEZIER"
  controls="0.1 0.2 0.3 0.4" angleDirection="NONE"/></Transform>
 <Variant mode="AMBIENT" target="alpha" value="0" duration="0.1" startOffset="0.1" interpolation="LINEAR" controls="0 0 1 1"
  angleDirection="NONE"/>
 <Gyro x="[ACCELEROMETER_X]" y="0" scaleX="1" scaleY="1" angle="0" alpha="255"/>
 <ScreenReader stringId="hello"><Parameter expression="1"/></ScreenReader>
 <PartDraw {MORE}>
  <Rectangle x="0" y="0" width="10" height="10"><Fill color="#ff0000"/></Rectangle>
  <RoundRectangle x="0" y="0" width="10" height="10" cornerRadiusX="2" cornerRadiusY="3"><Fill color="#ff0000">
   <LinearGradient startX="0" startY="0" endX="10" endY="0" colors="#ff0000 #00ff00" positions="0 1"/></Fill></RoundRectangle>
  <Ellipse x="0" y="0" width="10" height="20"><Fill color="#ff0000">
   <RadialGradient centerX="5" centerY="5" radius="5" colors="#ff0000 #00ff00" positions="0 1"/></Fill>
   <Stroke color="#ffffff" thickness="2" cap="ROUND" join="BEVEL" dashIntervals="1 2 3 4" dashPhase="1"/></Ellipse>
  <Line startX="0" startY="0" endX="10" endY="10"><Stroke color="#ffffff" thickness="2"/></Line>
  <Arc centerX="5" centerY="5" width="10" height="10" {SWEEP} direction="COUNTER_CLOCKWISE">
   <Stroke color="#ffffff" thickness="2" cap="SQUARE">
    <SweepGradient centerX="5" centerY="5" {SWEEP} direction="CLOCKWISE" colors="#ff0000 #00ff00" positions="0 1"/></Stroke>
   <Transform target="endAngle" value="[MINUTE] * 6"/></Arc>
  <Arc centerX="5" centerY="5" width="10" height="10" {SWEEP}>
   <WeightedStroke colors="#ff0000 #00ff00" weights="1 2" discreteGap="2" interpolate="FALSE" thickness="2" cap="BUTT" join="MITER"/></Arc>
 </PartDraw>
 <PartImage {MORE}><Image resource="white"/>
  <ImageFilters><HsbFilter hueRotate="90" saturate="0.5" brightness="0.8"/></ImageFilters></PartImage>
</Group>""", '<Metadata key="X" value="y"/>')

TEXT = watchface(f"""
<PartText {MORE}><Reference name="r" source="alpha" defaultValue="1"/>
 <Text align="END" verticalAlign="CENTER_ON_BASELINE" ellipsis="TRUE" maxLines="2" lineSpacing="2" isAutoSize="TRUE">
 <Font family="box" size="20" minSize="10" color="#ffffff" letterSpacing="0.1" slant="ITALIC" weight="BOLD" width="CONDENSED">
  <Shadow color="#000000" offsetX="1" offsetY="1" radius="2"><OutGlow color="#ff0000" radius="3">
  <Outline color="#00ff00" width="1"><Underline><StrikeThrough><Upper><Template>%s<Parameter expression="[REFERENCE.r]"/></Template>
  </Upper></StrikeThrough></Underline></Outline></OutGlow></Shadow></Font></Text></PartText>
<PartText x="0" y="0" width="100" height="20"><Text><Font family="box" size="20"><Lower><Template>hello</Template></Lower>
 <InlineImage resource="white" width="10" height="10" color="#ff0000" overlapLeft="1" overlapRight="1"/></Font></Text></PartText>
<PartText x="0" y="0" width="100" height="20"><TextCircular align="CENTER" verticalAlign="CENTER" ellipsis="FALSE" isAutoSize="FALSE"
 centerX="50" centerY="50" width="80" height="80" {SWEEP} direction="COUNTER_CLOCKWISE"><Font family="box" size="20">abc</Font></TextCircular></PartText>
<PartText x="0" y="0" width="100" height="20"><Text><BitmapFont family="digits" size="20" color="#ff0000" letterSpacing="0.1"><Template>%d<Parameter
 expression="[DAY]"/></Template></BitmapFont></Text></PartText>""", """<BitmapFonts><BitmapFont name="digits">
 <Character name="0" resource="white" width="40" height="40" marginLeft="1" marginTop="1" marginRight="1" marginBottom="1"/>
 <Word name="10" resource="wide" width="80" height="40" marginLeft="1" marginTop="1" marginRight="1" marginBottom="1"/></BitmapFont></BitmapFonts>""")

CLOCKS = watchface(f"""
<AnalogClock {PLACE} renderMode="SOURCE" tintColor="#ffffffff">
 <HourHand x="220" y="125" width="10" height="100" pivotX="0.5" pivotY="1" alpha="255" resource="hand" tintColor="#ff0000"/>
 <MinuteHand x="220" y="125" width="10" height="100" pivotX="0.5" pivotY="1" alpha="255" resource="hand" tintColor="#00ff00"/>
 <SecondHand x="220" y="125" width="10" height="100" pivotX="0.5" pivotY="1" alpha="255" resource="hand" tintColor="#0000ff"><Sweep frequency="5"/></SecondHand>
 <SecondHand x="220" y="125" width="10" height="100" resource="hand"><Tick strength="0.5" duration="0.2"/></SecondHand>
</AnalogClock>
<DigitalClock {PLACE} renderMode="SOURCE" tintColor="#ffffffff">
 <TimeText x="0" y="0" width="100" height="40" pivotX="0.5" pivotY="0.5" angle="0" alpha="255" tintColor="#ff0000" format="hh:mm:ss"
  hourFormat="SYNC_TO_DEVICE" align="START" verticalAlign="TOP"><Font family="box" size="20" color="#ffffff" slant="NORMAL" weight="NORMAL" width="NORMAL"/></TimeText>
</DigitalClock>""")

CONFIGURATIONS = f"""<WatchFace width="450" height="450" clipShape="RECTANGLE" cornerRadiusX="10" cornerRadiusY="10">
<UserConfigurations>
 <ListConfiguration id="l" displayName="style" icon="white" screenReaderText="style" highlight="white" defaultValue="a">
  <ListOption id="a" displayName="hello" icon="white" screenReaderText="hello" childSettingIds="c" complicationSlotIds="0"/>
  <ListOption id="b" displayName="B"/></ListConfiguration>
 <BooleanConfiguration id="b" displayName="B" icon="white" screenReaderText="b" highlight="white" defaultValue="TRUE"/>
 <ColorConfiguration id="c" displayName="C" icon="white" screenReaderText="c" highlight="white" defaultValue="r">
  <ColorOption id="r" displayName="Red" icon="white" screenReaderText="r" colors="#ff0000 #800000"/>
  <ColorOption id="g" displayName="Green" colors="#00ff00 #008000"/></ColorConfiguration>
 <Flavors defaultValue="f"><Flavor id="f" displayName="F" icon="white" screenReaderText="f">
  <Configuration id="l" optionId="b" screenReaderText="x"/></Flavor></Flavors>
</UserConfigurations>
<Scene backgroundColor="[CONFIGURATION.c.1]">
 <ListConfiguration id="l"><ListOption id="a">{part('<Rectangle x="0" y="0" width="50" height="50"><Fill color="#ffffff"/></Rectangle>')}</ListOption>
  <ListOption id="b">{part('<Rectangle x="50" y="0" width="50" height="50"><Fill color="[CONFIGURATION.c.0]"/></Rectangle>')}</ListOption></ListConfiguration>
 <BooleanConfiguration id="b"><BooleanOption id="TRUE">{part('<Rectangle x="100" y="0" width="50" height="50"><Fill color="#0000ff"/></Rectangle>')}</BooleanOption></BooleanConfiguration>
 <Condition><Expressions><Expression name="e">[CONFIGURATION.l] == "b"</Expression></Expressions>
  <Compare expression="e">{part('<Rectangle x="150" y="0" width="50" height="50"><Fill color="#00ffff"/></Rectangle>')}</Compare>
  <Default>{part('<Rectangle x="200" y="0" width="50" height="50"><Fill color="#00ffff"/></Rectangle>')}</Default></Condition>
</Scene></WatchFace>"""

PROVIDER = ('defaultSystemProvider="WATCH_BATTERY" defaultSystemProviderType="RANGED_VALUE" primaryProvider="a/b.StepsService" '
            'primaryProviderType="SHORT_TEXT" secondaryProvider="a/b.Other" secondaryProviderType="SHORT_TEXT"')
ARC = f'centerX="50" centerY="50" width="90" height="90" thickness="10" {SWEEP} direction="CLOCKWISE" isRoundEdge="TRUE" outlinePadding="1"'
BOX = 'x="0" y="0" width="100" height="100" outlinePadding="1"'
BODY = part('<Text><Font family="box" size="20"><Template>%s<Parameter expression="[COMPLICATION.TEXT]"/></Template></Font></Text>', "PartText",
            width=100, height=100)
COMPLICATIONS = watchface("".join(f"""
<ComplicationSlot slotId="{i}" displayName="Slot" supportedTypes="SHORT_TEXT RANGED_VALUE" isCustomizable="TRUE" name="s" {PLACE} tintColor="#ffffff"
 blendMode="SRC_OVER"><DefaultProviderPolicy {PROVIDER}/>{bounding}
 <Complication type="SHORT_TEXT">{BODY}</Complication></ComplicationSlot>""" for i, bounding in enumerate((
    f"<BoundingArc {ARC}/>", f"<BoundingBox {BOX}/>", f"<BoundingOval {BOX}/>", f'<BoundingRoundBox {BOX} cornerRadius="5"/>'))))

ALL = {"shapes": SHAPES, "text": TEXT, "clocks": CLOCKS, "configurations": CONFIGURATIONS, "complications": COMPLICATIONS}
