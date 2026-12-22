"""ArchCable based on ArchPipe
ArchCable is inspired by ArchWindow class.
Some parts of code are taken from there
"""

# ***************************************************************************
# *   Copyright 2024 SargoDevel <sargo-devel at o2 dot pl>                  *
# *                                                                         *
# *   This program is free software; you can redistribute it and/or modify  *
# *   it under the terms of the GNU Lesser General Public License (LGPL)    *
# *   as published by the Free Software Foundation; either version 2 of     *
# *   the License, or (at your option) any later version.                   *
# *   for detail see the LICENSE text file.                                 *
# *                                                                         *
# *   This program is distributed in the hope that it will be useful,       *
# *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
# *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
# *   GNU Lesser General Public License for more details.                   *
# *                                                                         *
# *   You should have received a copy of the GNU Library General Public     *
# *   License along with this program; if not, write to the Free Software   *
# *   Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA  02111-1307  *
# *   USA                                                                   *
# *                                                                         *
# ***************************************************************************/


import os
import math
import FreeCAD
import Draft
import DraftGeomUtils
import Part
from freecad.cables.archCableMainShape import ArchCableMainShape
from freecad.cables.archCableMainShape import ViewProviderCableMainShape
from freecad.cables import wireFlex
from freecad.cables import wireutils
from freecad.cables.cableutils import logmsg
from freecad.cables import compoundPath
from freecad.cables import iconPath
from freecad.cables import translate
from freecad.cables import QT_TRANSLATE_NOOP


CLASS_CABLE_ICON = os.path.join(iconPath, "classArchCable.svg")
tol = 1e-6     # tolerance for isEqual() comparison
ModuleName = __name__.split('.')[-1]


class ArchCable(ArchCableMainShape):
    """The ArchCable class
    """
    def __init__(self, obj):
        # super().__init__(obj)
        ArchCableMainShape.__init__(self, obj)
        from ArchIFC import IfcTypes
        if "Cable Segment" in IfcTypes:
            obj.IfcType = "Cable Segment"
            if hasattr(obj, "PredefinedType"):
                obj.PredefinedType = "CABLESEGMENT"
        else:
            # IFC2x3 does not know a Cable Segment
            obj.IfcType = "Building Element Proxy"
        self.setDefaultShapeParameters(obj)

    def setDefaultShapeParameters(self, obj):
        ArchCableMainShape.setDefaultShapeParameters(self, obj)
        obj.StrippedWireLength = 8.0

    def setDefaultSubwireParameters(self, obj):
        if hasattr(obj, "SubWires") and obj.SubWires:
            for w in obj.SubWires:
                w.BoundarySegmentStart = 2.0
                w.BoundarySegmentEnd = 10.0
        obj.SubWiresPathType = 'Wire'
        obj.SubWiresFilletRadius = 1.0

    def setProperties(self, obj):
        ArchCableMainShape.setProperties(self, obj)
        pl = obj.PropertiesList
        if "SubProfiles" not in pl:
            obj.addProperty("App::PropertyLinkList", "SubProfiles", "Cable",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "List of Sub Profiles on " +
                                "both ends of the cable"))
        if "SubWires" not in pl:
            obj.addProperty("App::PropertyLinkList", "SubWires", "Cable",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "List of Sub Wires on both " +
                                "ends of the cable"))
        if "SubColors" not in pl:
            obj.addProperty("App::PropertyStringList", "SubColors", "Cable",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "List of Sub Cable Colors " +
                                "on both ends of the cable. Example: " +
                                "['J:0', 'L1:1', 'N:2', 'PE:3', 'CU:-1']"))
        if "ShowSubLines" not in pl:
            obj.addProperty("App::PropertyBool", "ShowSubLines", "Cable",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "Shows/hides all sub " +
                                "lines: base wire, sub profiles, sub wires"))
        if "StrippedWireLength" not in pl:
            obj.addProperty("App::PropertyLength", "StrippedWireLength",
                            "CableShape",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "Maximum length of the " +
                                "stripped end of a wire. See also: " +
                                "StrippedWireLengthLimited"))
        if "StrippedWireLengthLimited" not in pl:
            obj.addProperty("App::PropertyBool", "StrippedWireLengthLimited",
                            "CableShape",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "Limiting the length of " +
                                "the stripped end to the distance between " +
                                "the last two points of the wire. This " +
                                "allows, for example, the length of the " +
                                "stripped wire to be matched to the length " +
                                "of the connected terminal."))
            obj.StrippedWireLengthLimited = True
        if "AutoLabelSubLines" not in pl:
            obj.addProperty("App::PropertyBool", "AutoLabelSubLines", "Cable",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "Automatically " +
                                "change labels of all sub lines: base wire, " +
                                "sub profiles, sub wires"))
        if "BaseWireFilletRadius" not in pl:
            obj.addProperty("App::PropertyLength", "BaseWireFilletRadius",
                            "CableShape",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "Changes fillet " +
                                "radius of base object which finally " +
                                "changes fillet radius of a cable"))
        if "SubWiresFilletRadius" not in pl:
            obj.addProperty("App::PropertyLength", "SubWiresFilletRadius",
                            "CableShape",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "Changes fillet " +
                                "radius of all sub wires objects"))
        if "CableRotation" not in pl:
            obj.addProperty("App::PropertyAngle", "CableRotation", "Cable",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "Changes rotation " +
                                "of a cable by changing cable profile " +
                                "attachment offset angle"))
        if "ConductorGauge" not in pl:
            obj.addProperty("App::PropertyFloat", "ConductorGauge",
                            "CableShape",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "Gauge [mm^2] of conductor " +
                                "wire if profile not used"))
        if "InsulationThickness" not in pl:
            obj.addProperty("App::PropertyLength", "InsulationThickness",
                            "CableShape",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "Thickness of single " +
                                "insulation if profile not used"))
        if "SubWiresShapeHidden" not in pl:
            obj.addProperty("App::PropertyBool", "SubWiresShapeHidden",
                            "CableShape",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "Hides shape of all " +
                                "subwires"))
        if "Profile" in pl and obj.getGroupOfProperty("Profile") == "Pipe":
            obj.setGroupOfProperty("Profile", "Cable")
            obj.setDocumentationOfProperty("Profile", QT_TRANSLATE_NOOP(
                "App::Property", "An optional closed profile to base this " +
                "cable on"))
        if "Length" in pl and obj.getGroupOfProperty("Length") == "Pipe":
            obj.setGroupOfProperty("Length", "CableShape")
            obj.setDocumentationOfProperty("Length", QT_TRANSLATE_NOOP(
                "App::Property", "The length of this cable"))
        if "BaseWirePathType" not in pl:
            obj.addProperty("App::PropertyEnumeration", "BaseWirePathType",
                            "CableShape",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "Type of base wire shape"))
            obj.BaseWirePathType = ['Wire', 'BSpline_P', 'BSpline_K',
                                    'Customized']
        if "SubWiresPathType" not in pl:
            obj.addProperty("App::PropertyEnumeration", "SubWiresPathType",
                            "CableShape",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "Type of all sub wires " +
                                "shape"))
            obj.SubWiresPathType = ['Wire', 'BSpline_P', 'BSpline_K',
                                    'Customized']

        proplist = ["Diameter", "OffsetStart", "OffsetEnd", "ProfileType",
                    "WallThickness"]
        for prop in proplist:
            if (prop in pl) and \
               (str(obj.getPropertyStatus(prop)[0]) != "Hidden"):
                obj.setPropertyStatus(prop, "Hidden")

        self.Type = "Pipe"

    def onDocumentRestored(self, obj):
        ArchCableMainShape.onDocumentRestored(self, obj)
        # self.setProperties(obj)
        # obj.Proxy = self

    def onChanged(self, obj, prop):
        # FreeCAD.Console.PrintMessage(f"{obj.Label}", f"onChanged(start): {prop}\n")
        ArchCableMainShape.onChanged(self, obj, prop)
        if prop == "ShowSubLines" and hasattr(obj, "SubProfiles") \
           and hasattr(obj, "SubWires"):
            if obj.SubProfiles:
                for p in obj.SubProfiles:
                    p.ViewObject.show() if obj.ShowSubLines \
                        else p.ViewObject.hide()
            if obj.SubWires:
                for w in obj.SubWires:
                    w.ViewObject.show() if obj.ShowSubLines \
                        else w.ViewObject.hide()
            if obj.Base:
                obj.Base.ViewObject.show() if obj.ShowSubLines \
                    else obj.Base.ViewObject.hide()
        if prop == "AutoLabelSubLines" and obj.AutoLabelSubLines:
            self.setSubLinesLabels(obj)
        if prop == "Label" and obj.AutoLabelSubLines:
            self.setSubLinesLabels(obj)
        if prop == "Shape":
            length = self.calculateCableLength(obj)
            if length != obj.Length:
                obj.Length = length
            self.updatePropsWireTypesAndRadius(obj)
        if prop == "BaseWireFilletRadius":
            if hasattr(obj.Base, 'FilletRadius'):
                if obj.Base.FilletRadius != obj.BaseWireFilletRadius:
                    obj.Base.FilletRadius = obj.BaseWireFilletRadius
            if hasattr(obj.Base, 'MinimumFilletRadius'):
                if obj.Base.MinimumFilletRadius != obj.BaseWireFilletRadius:
                    obj.Base.MinimumFilletRadius = obj.BaseWireFilletRadius
        if prop == "BaseWirePathType":
            if not obj.BaseWirePathType == 'Customized':
                if hasattr(obj.Base, 'Links') and \
                        len(obj.Base.Shape.Wires) > 1:
                    if hasattr(obj.Base.Links[0], 'PathType'):
                        if obj.Base.Links[0].PathType != obj.BaseWirePathType:
                            obj.Base.Links[0].PathType = obj.BaseWirePathType
                    if hasattr(obj.Base.Links[-1], 'PathType'):
                        if obj.Base.Links[-1].PathType != obj.BaseWirePathType:
                            obj.Base.Links[-1].PathType = obj.BaseWirePathType
                elif hasattr(obj.Base, 'PathType') and obj.BaseWirePathType \
                        in obj.Base.getEnumerationsOfProperty('PathType'):
                    if obj.Base.PathType != obj.BaseWirePathType:
                        obj.Base.PathType = obj.BaseWirePathType
                if obj.BaseWirePathType == 'Wire':
                    obj.setPropertyStatus('BaseWireFilletRadius', "-Hidden")
                if obj.BaseWirePathType in ['BSpline_P', 'BSpline_K']:
                    obj.setPropertyStatus('BaseWireFilletRadius', "Hidden")
        if prop == "SubWiresFilletRadius":
            if obj.SubWires:
                for subw in obj.SubWires:
                    if hasattr(subw, "FilletRadius"):
                        if subw.FilletRadius != obj.SubWiresFilletRadius:
                            subw.FilletRadius = obj.SubWiresFilletRadius
        if prop == "SubWiresPathType":
            if not obj.SubWiresPathType == 'Customized' and obj.SubWires:
                for subw in obj.SubWires:
                    if hasattr(subw, "PathType"):
                        if subw.PathType != obj.SubWiresPathType:
                            subw.PathType = obj.SubWiresPathType
        if prop == "CableRotation":
            obj.Profile.AttachmentOffset.Rotation.Angle = \
                math.radians(obj.CableRotation)
        if prop == "ConductorGauge" or prop == "InsulationThickness":
            obj.Diameter = math.sqrt(obj.ConductorGauge/math.pi)*2 + \
                obj.InsulationThickness.Value*2
        if prop == "StrippedWireLength":
            self.updateStartEndOffsets(obj)
            if obj.StrippedWireLength not in [obj.OffsetStart, obj.OffsetEnd]:
                obj.StrippedWireLength = max(obj.OffsetStart, obj.OffsetEnd)
        if prop == "Profile":
            if obj.Profile:
                obj.setPropertyStatus("ConductorGauge", "Hidden")
                obj.setPropertyStatus("InsulationThickness", "Hidden")
            else:
                obj.setPropertyStatus("ConductorGauge", "-Hidden")
                obj.setPropertyStatus("InsulationThickness", "-Hidden")
        if prop == 'SubWiresPathType' and obj.Profile:
            if obj.SubWiresPathType == 'Wire':
                hide_list = []
                unhide_list = ['SubWiresFilletRadius']
            if obj.SubWiresPathType == 'BSpline_P':
                hide_list = ['SubWiresFilletRadius']
                unhide_list = []
            if obj.SubWiresPathType == 'BSpline_K':
                hide_list = ['SubWiresFilletRadius']
                unhide_list = []
            if obj.SubWiresPathType == 'Customized':
                hide_list = []
                unhide_list = ['SubWiresFilletRadius']
            for element in hide_list:
                if hasattr(obj, element):
                    obj.setPropertyStatus(element, "Hidden")
            for element in unhide_list:
                if hasattr(obj, element):
                    obj.setPropertyStatus(element, "-Hidden")

    def onBeforeChange(self, obj, prop):
        # FreeCAD.Console.PrintMessage(f"{obj.Label}", f"onBeforeChange(start): {prop}\n")
        super().onBeforeChange(obj, prop)
        if hasattr(obj, 'SubProfiles') and len(obj.SubProfiles) > 1:
            self.readjustEndProfile(obj)
            if prop == "BaseWireFilletRadius":
                obj.SubProfiles[1].MapMode = "Deactivated"
            if prop == "BaseWirePathType":
                obj.SubProfiles[1].MapMode = "Deactivated"

    def execute(self, obj):
        # FreeCAD.Console.PrintMessage(f"{obj.Label}", "execute start\n")

        # Prepare to process Component Additions and Subtractions
        pl0 = FreeCAD.Placement()
        additions = obj.Additions
        subtractions = obj.Subtractions
        if additions:
            obj.Additions = []
        if subtractions:
            obj.Subtractions = []
        pl = obj.Placement
        if not obj.Placement.isIdentity():
            obj.Placement = pl0

        if not obj.SubProfiles:
            self.updateStartEndOffsets(obj)
            offset_start, offset_end = self.getOffsetLimits(obj, obj.Base)
            obj.OffsetStart, obj.OffsetEnd = offset_start, offset_end
            ArchCableMainShape.execute(self, obj)
            main_shape = obj.Shape
            if not obj.Shape.Wires:
                return
            shapes = []
            shapes.append(main_shape)
            if obj.OffsetStart > 0 and obj.OffsetEnd > 0:
                shapes.extend(self.buildStrips(obj))
            sh = Part.makeCompound(shapes)
            obj.Placement = pl
            if additions:
                obj.Additions = additions
            if subtractions:
                obj.Subtractions = subtractions
            if additions or subtractions:
                shadd = self.processSubShapes(obj, sh.Solids[0], pl)
                obj.Shape = Part.makeCompound([*shadd.Solids, *sh.Solids[1:]])
            else:
                obj.Shape = sh
        else:
            # check if subprofiles need recompute
            for s in obj.SubProfiles:
                if not s.isValid():
                    s.MapMode = "Deactivated"
            main_shape = self.makeMainShape(obj)
            if not main_shape:
                return
            if obj.SubWiresShapeHidden:
                sh = main_shape
            else:
                shapes = []
                shapes.append(main_shape)
                if obj.SubProfiles and obj.SubWires:
                    shapes += self.buildSubCables(obj)
                sh = Part.makeCompound(shapes)
            obj.Shape = sh
            self.readjustEndProfile(obj)
            self.rotateEndProfile(obj)
            self.readjustSubWires(obj)

            sh = obj.Shape
            # Process Component Additions and Subtractions
            if not pl.isIdentity():
                obj.Placement = pl
            if additions:
                obj.Additions = additions
            if subtractions:
                obj.Subtractions = subtractions
            if additions or subtractions:
                shadd = self.processSubShapes(obj, sh.Solids[0], pl)
                obj.Shape = Part.makeCompound([*shadd.Solids, *sh.Solids[1:]])
        obj.ShapeMemSize = self.calculateShapeMemSize(obj)
        # FreeCAD.Console.PrintMessage(f"{obj.Label}", "execute end\n")

    def getWire(self, obj):
        if hasattr(obj.Base, 'Shape') and len(obj.Base.Shape.Wires) > 1:
            if self.isBasePathContinuous(obj):
                edges = []
                last_vertex = None
                for wire in obj.Base.Shape.Wires:
                    if last_vertex:
                        if last_vertex.Point.isEqual(
                                wire.Vertexes[0].Point, tol):
                            edges.extend(wire.Edges)
                            last_vertex = wire.Vertexes[-1]
                        else:
                            rev_edges = wire.Edges
                            rev_edges.reverse()
                            edges.extend(rev_edges)
                            last_vertex = wire.Vertexes[0]
                    else:
                        edges.extend(wire.Edges)
                        last_vertex = wire.Vertexes[-1]
                w = Part.Wire(edges)
            else:
                return None
        else:
            w = ArchCableMainShape.getWire(self, obj)
        return w

    def getProfile(self, obj):
        p = ArchCableMainShape.getProfile(self, obj)
        if 0 in self.wireNrWithTwoColors(obj) and len(p.Edges) == 1:
            # make split profile for two-color insulation
            p = self.splitProfile(p)
        return p

    def splitProfile(self, p):
        # make split profile for two-color insulation
        pl = p.Placement.copy()
        e = p.Edges[0]
        last_p = e.LastParameter - e.FirstParameter
        p = e.split([last_p/4, last_p/2, last_p*3/4])
        p.Placement = pl
        return p

    def isBasePathContinuous(self, obj):
        '''Checks if base path (compound of many wires) is properly constructed
        It checks if:
        1. the path is continuous
        2. the first vertex of first wire is at the beginning of path
        3. the last vertex of last wire is at the end of path
        '''
        last_vertex = None
        for wire in obj.Base.Shape.Wires:
            if last_vertex:
                if last_vertex.Point.isEqual(wire.Vertexes[0].Point, tol):
                    last_vertex = wire.Vertexes[-1]
                elif last_vertex.Point.isEqual(
                        wire.Vertexes[-1].Point, tol):
                    last_vertex = wire.Vertexes[0]
                else:
                    logmsg(translate(
                        "Cables", "Base compound object not continuous or " +
                        "wrong direction of first wire in compound"),
                        "E", ModuleName, None, obj.Label)
                    return False
            else:
                last_vertex = wire.Vertexes[-1]
        if last_vertex.Point.isEqual(wire.Vertexes[0].Point, tol):
            logmsg(translate(
                "Cables", "Base compound has wrong direction of last wire",
                "E", ModuleName, None, obj.Label))
            return False
        return True

    def buildStrips(self, obj):
        radius = math.sqrt(obj.ConductorGauge/math.pi)
        shapes = []
        w = obj.Base.Shape.Wire1
        mid_len = abs(w.Length - obj.OffsetStart.Value - obj.OffsetEnd.Value)
        lengths = [obj.OffsetStart.Value, mid_len, obj.OffsetEnd.Value]
        split_wires = wireutils.splitWireByLengths(w, lengths)
        for i in [-2, -1]:
            prof = obj.Shape.Wires[i]
            norm = DraftGeomUtils.get_shape_normal(prof)
            v1 = prof.CenterOfMass
            if i == -2:
                wire = split_wires[0]
            else:
                wire = split_wires[2]
            circle = Part.Circle(v1, norm, radius)
            cprof = Part.Wire([Part.Edge(circle)])
            shape = wire.makePipeShell([cprof], True, False, 2)
            shapes.append(shape)
        return shapes

    def updateStartEndOffsets(self, obj):
        if hasattr(obj.Base, "Shape") and len(obj.Base.Shape.Wires) > 0:
            off_tol = 1e-2
            w = obj.Base.Shape.Wires[0]
            max_start_offset = w.Length/2.0 - off_tol
            max_end_offset = max_start_offset
            offset_start = min(obj.StrippedWireLength.Value, max_start_offset)
            offset_end = min(obj.StrippedWireLength.Value, max_end_offset)
            if obj.OffsetStart != offset_start:
                obj.OffsetStart = offset_start
            if obj.OffsetEnd != offset_end:
                obj.OffsetEnd = offset_end

    def calculateCableLength(self, obj):
        if obj.SubWires:
            nr_subw = int(len(obj.SubWires)/2)
            slist = []
            elist = []
            for i in range(nr_subw):
                slist.append(obj.SubWires[i].Length)
                elist.append(obj.SubWires[nr_subw+i].Length)
            slen = max(slist)
            elen = max(elist)
            if len(obj.Base.Shape.Wires) > 1:
                length = 0.0
                for w in obj.Base.Shape.Wires:
                    length += w.Length
                length = length + slen.Value + elen.Value
            else:
                length = obj.Base.Length.Value + slen.Value + elen.Value
        else:
            if len(obj.Base.Shape.Wires) > 1:
                length = 0.0
                for w in obj.Base.Shape.Wires:
                    length += w.Length
            else:
                length = obj.Base.Length.Value
        return length

    def makeSubProfiles(self, obj):
        profiles = []
        if obj.Profile:
            cl = Draft.make_clone(obj.Profile)
            # Set parent container if obj has StdPart parent container
            parent = wireutils.getStdPartParent(obj)
            if parent is not None:
                parent.addObject(cl)
            cl.AttachmentSupport = [(obj.Base, 'Vertex1'), (obj.Base, 'Edge1')]
            cl.MapMode = 'NormalToEdge'
            cl.MapReversed = False
            pl = FreeCAD.Placement(FreeCAD.Vector(0, 0, 0),
                                   FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1),
                                   0))
            cl.AttachmentOffset = pl
            profiles.append(cl)
            cl = Draft.make_clone(obj.Profile)
            # Set parent container if obj has StdPart parent container
            parent = wireutils.getStdPartParent(obj)
            if parent is not None:
                parent.addObject(cl)
            v_last = len(obj.Base.Shape.Vertexes)
            e_last = len(obj.Base.Shape.Edges)
            cl.AttachmentSupport = [(obj.Base, 'Vertex'+str(v_last)),
                                    (obj.Base, 'Edge'+str(e_last))]
            cl.MapMode = 'NormalToEdge'
            cl.MapReversed = False
            cl.AttachmentOffset = pl
            profiles.append(cl)
            obj.SubProfiles = profiles
            obj.Profile = obj.SubProfiles[0]
        return profiles

    def makeSubWires(self, obj):
        wires = []
        for i, profile in enumerate(obj.SubProfiles):
            norm = DraftGeomUtils.get_shape_normal(profile.Shape)
            if i == 1:
                norm = norm.negative()
            v_max = len(profile.Shape.Vertexes)
            nr_pts = int((len(profile.Shape.Wires) - 1)/2)
            for i in range(v_max-nr_pts, v_max):
                v1 = profile.Shape.Vertexes[i]
                v2_p = v1.Point + norm * 5
                v3_p = v1.Point + norm * 20
                w = wireFlex.make_wireflex_from_vectors([v1.Point, v2_p, v3_p])
                w.AttachmentSupport = [(profile, 'Vertex'+str(i+1))]
                w.MapMode = 'Translate'
                w.Vrtx_start = (profile, 'Vertex'+str(i+1))
                w.ExcludePenultimatePoints = True
                wires.append(w)
        obj.SubWires = wires
        return wires

    def buildSubCables(self, obj):
        shapes = []
        for idxp, subprofile in enumerate(obj.SubProfiles):
            sub_qty = int((len(subprofile.Shape.Wires)-1)/2)
            shapes1 = []
            shapes2 = []
            for idxw, p in enumerate(subprofile.Shape.Wires[1:sub_qty+1]):
                if obj.SubWires[idxw+sub_qty*idxp].Shape.Wires:
                    i = idxw + sub_qty*idxp
                    if i+1 in self.wireNrWithTwoColors(obj) and \
                       len(p.Edges) == 1:
                        # make split profile for two-color insulation
                        p = self.splitProfile(p)
                    subw = obj.SubWires[i]
                    p_in = subprofile.Shape.Wires[1+idxw+sub_qty]
                    # subwire insulation
                    shapes1.append(
                        self.buildSingleSubShape(obj, p, p_in, subw))
                    # bare subwire
                    shapes2.append(
                        self.buildSingleSubShape(obj, p_in, None, subw))
            shapes.extend(shapes1 + shapes2)
        return shapes

    def buildSingleSubShape(self, obj, profile_out, profile_in, subwire):
        shape = None
        wire = subwire.Shape.Wires[0]
        try:
            if profile_in:
                wire = self.addOffsetToWire(obj, subwire)
                shape = wire.makePipeShell([profile_out], True, False, 2)
                shape_in = wire.makePipeShell([profile_in], True, False, 2)
                # version with shell (ensures proper order of faces)
                # important for two-color insulation
                cut_s = shape.Faces[-2].cut(shape_in.Faces[-2])
                cut_e = shape.Faces[-1].cut(shape_in.Faces[-1])
                print(cut_s, cut_e)
                if not cut_s.Faces or not cut_e.Faces:
                    face_s = shape.Faces[-2]
                    face_e = shape.Faces[-1]
                else:
                    face_s = cut_s.Faces[0]
                    face_e = cut_e.Faces[0]
                shape = Part.makeSolid(Part.makeShell(shape.Faces[:-2] +
                                       shape_in.Faces[:-2] + [face_s, face_e]))
                # version with cut (simpler, but gives mixed order of faces)
                # shape = shape.cut(shape_in)
            else:
                shape = wire.makePipeShell([profile_out], True, False, 2)
        except Part.OCCError as err:
            logmsg(translate("Cables", "unable to build subshape based " +
                             "on {} subwire").format(subwire.Label),
                   "E", ModuleName, err, obj.Label)
            wx = Part.Wire(wire.Edges[0])
            shape = wx.makePipeShell([profile_out], True, False, 2)
        return shape

    def addOffsetToWire(self, obj, subwire, len_tol=tol):
        w = subwire.Shape.Wires[0]
        _, offset_end = self.getOffsetLimits(obj, subwire)
        if (w.Length - offset_end) <= len_tol:
            logmsg(translate(
                "Cables", "It is not possible to strip the specified length " +
                "of insulation from the shape based on {} subwire. The tip " +
                "is too short.").format(subwire.Label),
                "W", ModuleName, None, obj.Label)
            return w
        lengths = [w.Length - offset_end, offset_end]
        split_wires = wireutils.splitWireByLengths(w, lengths)
        if split_wires is not None:
            w_offset = split_wires[0]
        else:
            logmsg(translate(
                "Cables", "An error occurred while stripping the insulation " +
                "from the shape based on {} subwire.").format(subwire.Label),
                "E", ModuleName, None, obj.Label)
            w_offset = w
        return w_offset

    def getOffsetLimits(self, obj, basewire):
        """It returns offset limits depending on obj.StrippedWireLengthLimited
        state. If it is true the limits are calculated from obj.Points
        for extreme points. Otherwise it returns OffsetStart and OffsetStart
        values.
        """
        offset_s = obj.OffsetStart.Value
        offset_e = obj.OffsetEnd.Value
        if obj.StrippedWireLengthLimited:
            pts = getattr(basewire, "Points", [])
            if pts:
                len_start = (pts[1]-pts[0]).Length
                len_end = (pts[-1]-pts[-2]).Length
                if obj.OffsetStart.Value > len_start:
                    offset_s = len_start
                if obj.OffsetEnd.Value > len_end:
                    offset_e = len_end
        return offset_s, offset_e

    def readjustEndProfile(self, obj):
        if not hasattr(obj, 'SubProfiles') or len(obj.SubProfiles) < 2:
            return
        end_prof = obj.SubProfiles[1]
        if not end_prof.AttachmentSupport or not obj.Base:
            return
        old_pair = end_prof.AttachmentSupport[0][1]
        # e.g. old_pair = ('Vertex4','Edge3')
        v_last = len(obj.Base.Shape.Vertexes)
        e_last = len(obj.Base.Shape.Edges)
        if v_last == 0 or e_last == 0:
            return
        base_end_changed = False
        try:
            for i, name in enumerate(old_pair):
                if 'Vertex' in name:
                    if int(name.split('Vertex')[1]) != v_last:
                        base_end_changed = True
                if 'Edge' in name:
                    if int(name.split('Edge')[1]) != e_last:
                        base_end_changed = True
        except ValueError:
            base_end_changed = True
        if base_end_changed:
            end_prof.AttachmentSupport = [(obj.Base, 'Vertex'+str(v_last)),
                                          (obj.Base, 'Edge'+str(e_last))]
            end_prof.MapReversed = False
        if end_prof.MapMode != "NormalToEdge":
            end_prof.MapMode = "NormalToEdge"

    def getEndProfileAngleDiff(self, obj):
        # End face of cable main body (jacket):
        cable_wire_end = obj.Shape.Solids[0].Wires[-1]
        v1_cable_end = cable_wire_end.Edges[0].Vertexes[0].Point
        angle = None
        if obj.SubProfiles:
            end_prof = obj.SubProfiles[1]
            if end_prof.Shape.Wires:
                norm = DraftGeomUtils.get_shape_normal(end_prof.Shape)
                v1_profile = end_prof.Shape.Wires[0].Vertexes[0].Point
                v0 = end_prof.Shape.BoundBox.Center
                v1_cable_end_diff = v1_cable_end - v0
                v1_profile_diff = v1_profile - v0
                angle = v1_cable_end_diff.getAngle(v1_profile_diff)
                if v1_profile_diff.cross(v1_cable_end_diff).dot(norm) < 0:
                    angle = -angle
        return angle

    def rotateEndProfile(self, obj):
        angle = self.getEndProfileAngleDiff(obj)
        prof = obj.SubProfiles[1]
        if abs(angle) > 0.001:
            angle_deg = math.degrees(angle)
            old_angle_deg = math.degrees(prof.AttachmentOffset.Rotation.Angle)
            new_angle_deg = (old_angle_deg + angle_deg) % 360
            new_offset = FreeCAD.Placement(
                FreeCAD.Vector(0, 0, 0),
                FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), new_angle_deg))
            if not prof.AttachmentOffset.isSame(new_offset, tol):
                prof.AttachmentOffset = new_offset

    def readjustSubWires(self, obj):
        """It keeps the first edge of subwire normal to cable start/end face
        Additionally it sets this edge length to 5mm
        """
        first_edge_len = 5
        nr_subw = int(len(obj.SubWires)/2)
        for i, subw in enumerate(obj.SubWires):
            subp = obj.SubProfiles[0] if i < nr_subw else obj.SubProfiles[1]
            norm = DraftGeomUtils.get_shape_normal(subp.Shape)
            if i >= nr_subw:
                norm = norm.negative()
            pts = subw.Points
            pts[1] = pts[0] + norm*first_edge_len
            if (subw.Points[1] != pts[1]) or (2 in subw.Vrtxs_mid_idx):
                wireutils.removePointAttachment(plist=None, point_idx=1,
                                                obj=subw)
                subw.Points = pts

    def setSubLinesLabels(self, obj):
        ArchCableMainShape.setSubLinesLabels(self, obj)
        prefix = obj.Label
        tieA = '_A_'
        tieB = '_B_'
        suffixA = '_A'
        suffixB = '_B'
        prof = 'Profile'
        base = '_Base'
        nr = int(len(obj.SubWires)/2)
        for i in range(nr):
            suffix = obj.ViewObject.Proxy.getSolidName(obj, i+1)
            subA_l = prefix + tieA + suffix
            subB_l = prefix + tieB + suffix
            if obj.SubWires[i].Label != subA_l:
                obj.SubWires[i].Label = subA_l
            if obj.SubWires[i+nr].Label != subB_l:
                obj.SubWires[i+nr].Label = subB_l
        if len(obj.SubProfiles) == 2:
            profA_l = prefix + tieA + prof
            profB_l = prefix + tieB + prof
            if obj.SubProfiles[0].Label != profA_l:
                obj.SubProfiles[0].Label = profA_l
            if obj.SubProfiles[1].Label != profB_l:
                obj.SubProfiles[1].Label = profB_l
        if obj.Base:
            base_l = prefix + base
            if obj.Base.Label != base_l:
                obj.Base.Label = base_l
            if hasattr(obj.Base, 'Links') and len(obj.Base.Links) > 2:
                if Draft.getType(obj.Base.Links[0]) == 'Wire' and \
                        not hasattr(obj.Base.Links[0], 'Links'):
                    linkA_l = obj.Base.Label + suffixA
                    if obj.Base.Links[0].Label != linkA_l:
                        obj.Base.Links[0].Label = linkA_l
                if Draft.getType(obj.Base.Links[-1]) == 'Wire' and \
                        not hasattr(obj.Base.Links[-1], 'Links'):
                    linkB_l = obj.Base.Label + suffixB
                    if obj.Base.Links[-1].Label != linkB_l:
                        obj.Base.Links[-1].Label = linkB_l

    def updatePropsWireTypesAndRadius(self, obj):
        # update BaseWirePathType property
        pathtypes = []
        if hasattr(obj.Base, 'Links') and \
                len(obj.Base.Shape.Wires) > 1:
            if hasattr(obj.Base.Links[0], 'PathType'):
                pathtypes.append(obj.Base.Links[0].PathType)
            if hasattr(obj.Base.Links[-1], 'PathType'):
                pathtypes.append(obj.Base.Links[-1].PathType)
        elif hasattr(obj.Base, 'PathType'):
            pathtypes.append(obj.Base.PathType)
        s = set(pathtypes)
        pathtype = s.pop() if len(s) == 1 else "Customized"
        if pathtype in obj.getEnumerationsOfProperty('BaseWirePathType'):
            if obj.BaseWirePathType != pathtype:
                obj.BaseWirePathType = pathtype
        else:
            if obj.BaseWirePathType != "Customized":
                obj.BaseWirePathType = "Customized"
        # update SubWiresPathType property
        pathtypes = []
        for w in obj.SubWires:
            if hasattr(w, 'PathType'):
                pathtypes.append(w.PathType)
        s = set(pathtypes)
        pathtype = s.pop() if len(s) == 1 else "Customized"
        if obj.SubWiresPathType != pathtype and \
                pathtype in obj.getEnumerationsOfProperty('SubWiresPathType'):
            obj.SubWiresPathType = pathtype
        # update BaseWire radius
        if hasattr(obj.Base, 'FilletRadius'):
            if obj.BaseWireFilletRadius != obj.Base.FilletRadius:
                obj.BaseWireFilletRadius = obj.Base.FilletRadius
        elif hasattr(obj.Base, 'MinimumFilletRadius'):
            if obj.BaseWireFilletRadius != obj.Base.MinimumFilletRadius:
                obj.BaseWireFilletRadius = obj.Base.MinimumFilletRadius
        # update SubWires fillet radius
        radiuslist = []
        for w in obj.SubWires:
            if hasattr(w, 'FilletRadius'):
                radiuslist.append(w.FilletRadius.Value)
        s = set(radiuslist)
        if len(s) == 1:
            radius = s.pop()
            if obj.SubWiresFilletRadius.Value != radius:
                obj.SubWiresFilletRadius.Value = radius

    def wireNrWithTwoColors(self, obj):
        wire_list = []
        w0 = []
        if obj.Material is not None:
            if hasattr(obj.Material, "Names"):
                names = obj.Material.Names
                duplicates = [i for i in set(names) if names.count(i) > 1]
                if hasattr(obj, "SubWires"):
                    w_max = int(len(obj.SubWires)/2)
                else:
                    w_max = 1
                if obj.ViewObject.Proxy.getSolidName(obj, 0) in duplicates:
                    w0 = [0]
                wire_list = [[i+1, i+1+w_max] for i in range(w_max)
                             if obj.ViewObject.Proxy.getSolidName(obj, i+1)
                             in duplicates]
                wire_list = [i for sub in wire_list for i in sub]
        return w0 + wire_list


class ViewProviderCable(ViewProviderCableMainShape):
    """A View Provider for the ArchCable object
    """

    def __init__(self, vobj):
        ViewProviderCableMainShape.__init__(self, vobj)

    def getIcon(self):
        return CLASS_CABLE_ICON

    def updateData(self, obj, prop):
        ViewProviderCableMainShape.updateData(self, obj, prop)
        if prop == "Shape" and hasattr(obj.ViewObject, "UseMaterialColor"):
            if obj.ViewObject.UseMaterialColor:
                self.colorize(obj)

    def onChanged(self, vobj, prop):
        # FreeCAD.Console.PrintMessage(f"ViewProviderCable: {prop}\n")
        if prop == "ShapeAppearance" and hasattr(vobj, "UseMaterialColor"):
            if vobj.UseMaterialColor:
                self.colorize(vobj.Object)
        if prop == "UseMaterialColor" and vobj.UseMaterialColor:
            self.colorize(vobj.Object)
        ViewProviderCableMainShape.onChanged(self, vobj, prop)

    def claimChildren(self):
        children = ViewProviderCableMainShape.claimChildren(self)
        self.removeDuplicateSubElementsFromAdditions(self.Object)
        if hasattr(self, "Object"):
            if hasattr(self.Object, "SubProfiles"):
                children.extend(self.Object.SubProfiles)
            if hasattr(self.Object, "SubWires"):
                children.extend(self.Object.SubWires)
        return children

    def removeDuplicateSubElementsFromAdditions(self, obj):
        # Removes duplicates of children created in cables ver<=1.4
        # Function will be removed in the future
        addition_list = obj.Additions.copy()
        for a in addition_list:
            if a in obj.SubProfiles or a in obj.SubWires:
                addition_list.remove(a)
        if len(addition_list) != len(obj.Additions):
            obj.Additions = addition_list

    def colorize(self, obj):

        def _shapeAppearanceMaterialIsSame(sapp_mat1, sapp_mat2):
            for prop in (
                "AmbientColor",
                "DiffuseColor",
                "EmissiveColor",
                "Shininess",
                "SpecularColor",
                "Transparency",
            ):
                if getattr(sapp_mat1, prop) != getattr(sapp_mat2, prop):
                    return False
            return True

        def _shapeAppearanceIsSame(sapp1, sapp2):
            if len(sapp1) != len(sapp2):
                return False
            for sapp_mat1, sapp_mat2 in zip(sapp1, sapp2):
                if not _shapeAppearanceMaterialIsSame(sapp_mat1, sapp_mat2):
                    return False
            return True

        if not obj.Shape:
            return
        if not obj.Shape.Solids:
            return

        # Object to get appearance from
        base = getattr(obj, "CloneOf", obj) or obj
        arch_mat = getattr(base, "Material", None)
        if arch_mat is None:
            same_material = _shapeAppearanceMaterialIsSame(
                obj.ViewObject.ShapeAppearance[0],
                base.ViewObject.ShapeAppearance[0])
            # No Material, use the primary color for all faces.
            if len(base.ViewObject.ShapeAppearance) > 1 or not \
               same_material:
                obj.ViewObject.ShapeAppearance = \
                    (base.ViewObject.ShapeAppearance[0], )
            return
        if arch_mat.Proxy.Type not in ("MultiMaterial", "Material"):
            logmsg(translate(
                "Cables", "Cable's material, {}, is neither " +
                "Material nor MultiMaterial").format(arch_mat.Label),
                "E", ModuleName, None, obj.Label)
            return

        sapp = []
        base_sapp_mat = base.ViewObject.ShapeAppearance[0]
        for i, solid in enumerate(obj.Shape.Solids):
            mat_name = self.getSolidName(base, i)
            materials = self.getSolidMaterial(obj, arch_mat, mat_name)
            if not materials:
                # If no colors in material, use existing base color for
                # everything
                materials = [base_sapp_mat]

            # Cycle through material(s). The faces are kept in the proper order
            # by ArchCable methods
            n = len(materials)
            sapp.extend(materials[m % n] for m in range(len(solid.Faces)))
            # The last face always gets the 1st material to maintain the same
            # color on the cut faces
            sapp[-1] = materials[0]

        if not _shapeAppearanceIsSame(obj.ViewObject.ShapeAppearance, sapp):
            obj.ViewObject.ShapeAppearance = sapp

    def getSolidName(self, obj, idx):
        """It gets solid name based on SubColors pattern
        SubColors pattern example:
        ['J:0', 'L1:1,7', 'N:2,8', 'PE:3,9', 'CU:-1']
        It it also possible to skip indexes for second end of cable.
        They will be counted automatically by idx_norm
        Example:
        ['J:0', 'L1:1', 'N:2', 'PE:3', 'CU:-1']
        """
        name = None
        if len(obj.SubProfiles) > 0:
            nr_of_wires = int((len(obj.SubProfiles[0].Shape.Wires)-1)/2)
            if idx > 2*nr_of_wires and idx <= 3*nr_of_wires:
                idx_norm = idx - 2*nr_of_wires
            else:
                idx_norm = idx
        else:
            # single wire
            idx_norm = 1 if idx > 1 else idx
        if hasattr(obj, "SubColors"):
            for elm in obj.SubColors:
                pair = elm.split(':')
                name = pair[0] if (str(idx) in pair[1].split(',')) \
                    or ('-1' in pair[1].split(',')) \
                    else None
                if not name:
                    name = pair[0] if (str(idx_norm) in pair[1].split(',')) \
                        or ('-1' in pair[1].split(',')) \
                        else None
                if name:
                    break
        return name

    def getSolidMaterial(self, obj, arch_mat, mat_name):
        """Return the 0, 1, or 2 material(s) matching mat_name from the
        MultiMaterial arch_mat or just the single material if arch_mat
        is an ArchMaterial.
        If obj has a non-zero transparency, use that instead of the material
        transparency.
        """
        def _toMaterial(mat):
            # Convert ArchMaterial to a FreeCAD.Material
            t = obj_trans if obj_trans > 0 else mat.Transparency
            return FreeCAD.Material(
                DiffuseColor=mat.Color, Transparency=t/100.0)

        obj_trans = obj.ViewObject.Transparency
        if arch_mat.Proxy.Type == "Material":
            # There's no name to look up because it's just a single color
            return [_toMaterial(arch_mat)]

        indices = [
            i for i, name in enumerate(arch_mat.Names) if name == mat_name]
        return [_toMaterial(arch_mat.Materials[i]) for i in indices[:2]]


def getObjectsForCable(selectlist):
    """Gets selection list, preferably made by Gui.Selection.getSelection().
    It checks preconditions, groups objects, creates base compound if needed,
    and returns selected objects if preconditions are met

    Parameters
    ----------
    selectlist : selected objects list
        List of objects

    Returns
    -------
    tuple (baseobj, profileobj)
    """
    baseobj = None
    profileobj = None

    # detect profileobj
    if (len(selectlist) > 1) and hasattr(selectlist[-1], 'TypeId'):
        if selectlist[-1].TypeId in ['Part::Part2DObjectPython',
                                     'Part::FeaturePython',
                                     'Sketcher::SketchObject']:
            try:
                if selectlist[-1].Shape.Wires[0].isClosed():
                    profileobj = selectlist.pop()
            except (AttributeError, IndexError):
                pass

    # detect baseobj
    baselist = []
    for sel in selectlist:
        if sel.TypeId in ['Part::Part2DObjectPython', 'Part::FeaturePython']:
            if sel.Proxy.Type in ['Wire', 'Compound']:
                baselist.append(sel)
            if sel.Proxy.Type == 'Pipe' and sel.Base:
                baselist.append(sel.Base)
        elif sel.TypeId == 'Part::Compound':
            baselist = [sel]
            break
    if len(baselist) > 1:
        baseobj = compoundPath.make_compoundpath(baselist)
        baseobj.recompute()
    elif len(baselist) == 1:
        baseobj = baselist[0]

    return baseobj, profileobj


def makeCable(selectlist=None, baseobj=None, profileobj=None, gauge=0,
              length=0, placement=None, name=None):
    """Creates a cable object from the given base object.
    If selectlist is not None it takes precedence over baseobj and profileobj
    """
    if not FreeCAD.ActiveDocument:
        logmsg(translate("Cables", "No active document. Aborting"), "E")
        return
    if selectlist:
        baseobj, profileobj = getObjectsForCable(selectlist)
    if not baseobj:
        logmsg(translate("Cables", "No base object for cable. Aborting"), "E")
        return
    obj = FreeCAD.ActiveDocument.addObject("Part::FeaturePython", "Cable")
    obj.Label = name if name else translate("Cables", "Cable")
    ArchCable(obj)

    # Set parent container if baseobj has StdPart parent container
    parent = wireutils.getStdPartParent(baseobj)
    if parent is not None:
        parent.addObject(obj)

    if FreeCAD.GuiUp:
        ViewProviderCable(obj.ViewObject)
        baseobj.ViewObject.hide()
        if profileobj:
            profileobj.ViewObject.hide()
    obj.Base = baseobj
    if hasattr(obj.Base, "PathType"):
        if obj.Base.PathType in obj.getEnumerationsOfProperty(
                'BaseWirePathType'):
            obj.BaseWirePathType = obj.Base.PathType
        else:
            obj.BaseWirePathType = 'Customized'
    if hasattr(obj.Base, "FilletRadius"):
        obj.BaseWireFilletRadius = 1.0
    if profileobj:
        obj.Profile = profileobj
    else:
        if gauge:
            obj.ConductorGauge = gauge
        else:
            obj.ConductorGauge = 2.5
        obj.StrippedWireLength = 8
        obj.InsulationThickness.Value = 0.8
        obj.Width = obj.Diameter
        obj.Height = obj.Diameter
        obj.SubColors = createSubColorsList(0)
        obj.AutoLabelSubLines = True
        hide_list = ['SubWiresPathType', 'SubWiresFilletRadius']
        for element in hide_list:
            obj.setPropertyStatus(element, "Hidden")
    if placement:
        obj.Placement = placement
    # SubProfiles
    if obj.Profile and not obj.SubProfiles:
        obj.Proxy.makeSubProfiles(obj)
        FreeCAD.ActiveDocument.recompute()
        obj.SubColors = createSubColorsList(
            int(len(obj.Profile.Shape.Wires)-1)/2)
        # Subwires
        obj.Proxy.makeSubWires(obj)
        obj.Proxy.setDefaultSubwireParameters(obj)
        obj.ShowSubLines = True
        if obj.SubColors:
            obj.AutoLabelSubLines = True
        # Set parent container for subwires if parent container exists
        if parent is not None:
            parent.addObjects(obj.SubWires)
        # FreeCAD.ActiveDocument.recompute()
    return obj


def createSubColorsList(nr_of_wires):
    sub_colors = []
    if nr_of_wires == 0:
        sub_colors = ['L1:0', 'CU:-1']
    if nr_of_wires == 1:
        sub_colors = ['J:0', 'L1:1', 'CU:-1']
    if nr_of_wires == 2:
        sub_colors = ['J:0', 'L1:1', 'N:2', 'CU:-1']
    if nr_of_wires == 3:
        sub_colors = ['J:0', 'L1:1', 'N:2', 'PE:3', 'CU:-1']
    if nr_of_wires == 4:
        sub_colors = ['J:0', 'L1:1', 'L2:2', 'L3:3', 'PE:4', 'CU:-1']
    if nr_of_wires == 5:
        sub_colors = ['J:0', 'L1:1', 'L2:2', 'L3:3', 'N:4', 'PE:5',
                      'CU:-1']
    if nr_of_wires == 8:
        sub_colors = ['J:0', 'P1A:1', 'P1B:2', 'P2A:3', 'P2B:4',
                      'P3A:5', 'P3B:6', 'P4A:7', 'P4B:8', 'CU:-1']
    return sub_colors
