"""ArchCableBaseElement
"""

# ***************************************************************************
# *   Copyright 2025 SargoDevel <sargo-devel at o2 dot pl>                  *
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
import ArchComponent
import Part
import Import
from freecad.cables import cableTerminal
from freecad.cables import cableSupport
from freecad.cables import cableProfile
from freecad.cables import wireutils
from freecad.cables import libPath
from freecad.cables import presetsPath
from freecad.cables import translate
from freecad.cables import QT_TRANSLATE_NOOP
if FreeCAD.GuiUp:
    import FreeCADGui

presetfiles = [os.path.join(presetsPath, "presets.csv"),
               os.path.join(FreeCAD.getUserAppDataDir(), "Cables",
                            "presets.csv")]
libdirs = [libPath, os.path.join(FreeCAD.getUserAppDataDir(), "Cables", "lib")]
unit_schema_m2 = [4, 9]


class TaskPanelBaseElement:
    """This class shouldn't be used directly, it can be the base class only.
    The child class should have ui form.comboPreset QComboBox"""
    def __init__(self, obj, ui):
        self.form = FreeCADGui.PySideUic.loadUi(ui)
        self.obj = obj
        lib_cache.reset()
        self.presetnames, _ = obj.Proxy.getPresets(obj)
        self.obj.Proxy.updatePresetEnumeration(obj, self.presetnames)
        self.invalidpreset = False
        self.invalidpresetname = None
        self.oldSchema = FreeCAD.Units.getSchema()
        if self.oldSchema in unit_schema_m2:
            self.newSchema = 0
        else:
            self.newSchema = self.oldSchema

    def accept(self):
        # execute this code after child class accept method
        self.obj.Proxy.updatePresetEnumeration(self.obj, [self.obj.Preset])
        FreeCAD.ActiveDocument.commitTransaction()
        FreeCADGui.Control.closeDialog()
        FreeCAD.Units.setSchema(self.oldSchema)
        FreeCAD.ActiveDocument.recompute()
        FreeCADGui.ActiveDocument.resetEdit()

    def reject(self):
        FreeCAD.ActiveDocument.abortTransaction()
        FreeCADGui.Control.closeDialog()
        FreeCAD.Units.setSchema(self.oldSchema)
        FreeCAD.ActiveDocument.recompute()
        FreeCADGui.ActiveDocument.resetEdit()

    def updateProperty(self, pname, pvalue, callback):
        ptype = self.obj.getTypeIdOfProperty(pname)
        try:
            prop = getattr(self.obj, pname)
            if ptype == "App::PropertyEnumeration":
                enum_lst = self.obj.getEnumerationsOfProperty(pname)
                if pvalue < len(enum_lst):
                    if enum_lst[pvalue] != prop:
                        setattr(self.obj, pname, pvalue)
                else:
                    setattr(self.obj, pname, 0)
            elif ptype == "App::PropertyFloat" and pvalue != "custom":
                if type(pvalue).__name__ == "Quantity":
                    setattr(self.obj, pname, pvalue.Value)
                else:
                    if not math.isclose(float(pvalue), prop):
                        setattr(self.obj, pname, float(pvalue))
            elif ptype == "App::PropertyInteger":
                if int(pvalue) != prop:
                    setattr(self.obj, pname, int(pvalue))
            elif pvalue != "custom":
                if pvalue != prop:
                    setattr(self.obj, pname, pvalue)
            if hasattr(self.obj, "recompute"):
                self.obj.recompute(True)
        except (AttributeError, ValueError):
            FreeCAD.Console.PrintError(
                self.obj, f"Can't set {pname} with value: {pvalue}")
        if callback is not None:
            callback(pname, pvalue)

    def connectEnumVar(self, element, pname, callback=None):
        enumlist = self.obj.getEnumerationsOfProperty(pname)
        if enumlist is None:
            element.currentTextChanged.connect(
                lambda txtval: self.updateProperty(pname, txtval, callback))
        else:
            element.currentIndexChanged.connect(
                lambda idx: self.updateProperty(pname, idx, callback))

    def connectSpinVar(self, element, pname, callback=None):
        # disable recompute on every key press
        element.setProperty("keyboardTracking", False)
        element.valueChanged.connect(
            lambda value: self.updateProperty(pname, value, callback))

    def reloadPropertiesFromObj(self):
        if self.obj.Preset in self.presetnames:
            self.form.comboPreset.setCurrentText(self.obj.Preset)
        else:
            self.form.comboPreset.setCurrentIndex(0)
            self.invalidpreset = True
            self.invalidpresetname = self.obj.Preset
            setattr(self.obj, "Preset", 0)
            self.updateVisibility("Preset", 0)
            FreeCAD.Console.PrintError(
                self.obj.Label, f"{self.invalidpresetname} preset not found " +
                "in library.")


class BaseElement(ArchComponent.Component):
    """The ArchCableBaseElement object
    """
    def __init__(self, obj, eltype="CableBaseElement"):
        ArchComponent.Component.__init__(self, obj)
        BaseElement.setProperties(self, obj, eltype)
        self.ExtShape = None
        self.Terminals = self.findTerminals(obj)
        self.SnapLines = self.findSnapLines(obj)
        obj.ClaimChildren = True
        self.restored = True

    def setProperties(self, obj, eltype):
        pl = obj.PropertiesList
        if "Preset" not in pl:
            obj.addProperty("App::PropertyEnumeration", "Preset",
                            eltype,
                            QT_TRANSLATE_NOOP(
                                "App::Property", "The predefined set of " +
                                "parameters for this object. It can be " +
                                "changed by double-clicking the object " +
                                "in the Tree View"))
            presets, _ = self.getPresets(obj)
            self.updatePresetEnumeration(obj, presets)
        if "PresetInLibrary" not in pl:
            obj.addProperty("App::PropertyBool", "PresetInLibrary",
                            eltype,
                            QT_TRANSLATE_NOOP(
                                "App::Property", "It indicates if preset " +
                                "exists in the local or built-in library"))
            obj.setPropertyStatus("PresetInLibrary", "ReadOnly")
        if "NumberOfTerminals" not in pl:
            obj.addProperty("App::PropertyInteger", "NumberOfTerminals",
                            eltype,
                            QT_TRANSLATE_NOOP(
                                "App::Property", "The number of Terminals " +
                                "in this object"))
            obj.setPropertyStatus("NumberOfTerminals", "ReadOnly")
        if "NumberOfSnapLines" not in pl:
            obj.addProperty("App::PropertyInteger", "NumberOfSnapLines",
                            eltype,
                            QT_TRANSLATE_NOOP(
                                "App::Property", "The number of Snap " +
                                "Lines in this object"))
            obj.setPropertyStatus("NumberOfSnapLines", "ReadOnly")
        if "NumberOfSuppLines" in pl:
            # update objects created in ver.0.3.5 or earlier
            obj.NumberOfSnapLines = obj.NumberOfSuppLines
            obj.removeProperty("NumberOfSuppLines")
        if "ExtShapeSolids" not in pl:
            obj.addProperty("App::PropertyInteger", "ExtShapeSolids",
                            "Ext",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "The number of solids in " +
                                "an external shape loaded from file"))
            obj.setPropertyStatus("ExtShapeSolids", ["ReadOnly", "Hidden"])
        if "ExtColor" not in pl:
            obj.addProperty("App::PropertyColorList", "ExtColor",
                            "Ext",
                            QT_TRANSLATE_NOOP(
                                "App::Property", "The colors of external " +
                                "shape loaded from file"))
            obj.setPropertyStatus("ExtColor", ["ReadOnly", "Hidden"])
        if "ClaimChildren" not in pl:
            obj.addProperty("App::PropertyBool", "ClaimChildren",
                            eltype,
                            QT_TRANSLATE_NOOP(
                                "App::Property", "If it is true it will " +
                                "claim the linked Terminals and SnapLines " +
                                "as children in the Tree View."))
        if "UsePinNameInLabels" not in pl:
            obj.addProperty("App::PropertyBool", "UsePinNameInLabels",
                            eltype,
                            QT_TRANSLATE_NOOP(
                                "App::Property", "For all dependent " +
                                "Terminals, include their Pin Name property " +
                                "in their labels"))
        if "UseSnapNameInLabels" not in pl:
            obj.addProperty("App::PropertyBool", "UseSnapNameInLabels",
                            eltype,
                            QT_TRANSLATE_NOOP(
                                "App::Property", "For all dependent " +
                                "Snap Lines, include their Snap Name " +
                                "property in their labels"))
        self.Type = "Component"

    def onDocumentRestored(self, obj, eltype="CableBaseElement"):
        ArchComponent.Component.onDocumentRestored(self, obj)
        if not hasattr(obj, "ClaimChildren"):
            old_claim_children = True
        else:
            old_claim_children = False
        BaseElement.setProperties(self, obj, eltype)
        if old_claim_children:
            obj.ClaimChildren = True
        self.ExtShape = None
        self.Terminals = self.findTerminals(obj)
        self.SnapLines = self.findSnapLines(obj)
        # update library presence of preset
        self.setPropertyPresetInLibrary(obj)
        self.restored = True

    def onChanged(self, obj, prop):
        # FreeCAD.Console.PrintMessage(obj.Label, f"onChanged start: {prop}\n")
        undoredo = FreeCAD.ActiveDocument.Transacting
        ArchComponent.Component.onChanged(self, obj, prop)
        if prop == "Label" and not undoredo:
            self.changeTerminalLabels(obj)
            self.changeSnapLinesLabels(obj)
        if prop == "UsePinNameInLabels":
            self.changeTerminalLabels(obj)
        if prop == "UseSnapNameInLabels":
            self.changeSnapLinesLabels(obj)
        if prop == "NumberOfTerminals" and not undoredo:
            self.Terminals = self.findTerminals(obj)
            if len(self.Terminals) != obj.NumberOfTerminals:
                self.updateNumberOfTerminals(obj)
        if prop == "NumberOfSnapLines" and not undoredo:
            self.SnapLines = self.findSnapLines(obj)
            if len(self.SnapLines) != obj.NumberOfSnapLines:
                self.updateNumberOfSnapLines(obj)
        if prop == "Preset" and not undoredo:
            presetnames, presets = self.getPresets(obj)
            if obj.Preset in presetnames:
                self.updatePropertiesFromPreset(obj, presets)
            self.setPropertyPresetInLibrary(obj)
        if prop == "Base" and not undoredo:
            self.updatePropertyStatusForBase(
                obj, ["NumberOfTerminals", "NumberOfSnapLines"], "ReadOnly")
            self.updatePropertyStatusForBase(
                obj, ["NumberOfTerminals", "NumberOfSnapLines"], "Hidden")
            if obj.Base is not None:
                self.updatePropertyStatusForBase(obj, ["Preset"], "Hidden", 0)
                self.Terminals = self.findTerminals(obj)
                if self.Terminals:
                    for t in self.Terminals:
                        t.Proxy.setPropertiesReadWrite(t)
            obj.ExtColor = obj.ExtColor

    def execute(self, obj):
        terminals = self.findTerminals(obj)
        if len(terminals) != len(self.Terminals):
            obj.NumberOfTerminals = len(terminals)
        snaplines = self.findSnapLines(obj)
        if len(snaplines) != len(self.SnapLines):
            obj.NumberOfSnapLines = len(snaplines)

        if hasattr(obj, "Base") and obj.Base is None and \
           "Hidden" in obj.getPropertyStatus("Preset"):
            self.updatePropertyStatusForBase(obj, ["Preset"], "Hidden", 0)
            obj.Preset = obj.Preset

        pl = obj.Placement
        shapes = []
        sh = None
        if (hasattr(obj, "Base") and obj.Base is not None):
            # Shape taken from BaseElement
            ArchComponent.Component.execute(self, obj)
        elif hasattr(obj, "ExtShapeSolids") and obj.ExtShapeSolids > 0:
            if hasattr(self, "ExtShape") and self.ExtShape is not None:
                # Shape type: Fixed, new shape
                shapes.extend(self.ExtShape.Solids)
                self.ExtShape = None
            elif obj.ExtShapeSolids < len(obj.Shape.Solids):
                # Shape type: Fixed with modifications
                shapes.extend(obj.Shape.Solids[:obj.ExtShapeSolids])
            if shapes:
                sh = Part.makeCompound(shapes)
            if obj.Additions or obj.Subtractions:
                if sh is None:
                    sh = obj.Shape
                sh = self.processSubShapes(obj, sh, pl)
            if sh is not None:
                obj.Shape = sh
            elif obj.Material:
                # refresh colors
                obj.Material = obj.Material
        if self.Terminals:
            self.adjustTerminals(obj)
        if self.SnapLines:
            self.adjustSnapLines(obj)
        self.setPropertyPresetInLibrary(obj)

    def applyShape(self, obj, shape, placement, allowinvalid=False,
                   allownosolid=False):
        """Check the given shape, then assign it to the object.
        This is a very simplified copy of the ArchComponent.Component method.
        It is here to avoid removing redundant edges from the shape by the
        original method, because this would mix up colors from obj.Base.
        This method should only be used in case of obj.Base is not None.
        """
        if shape:
            if not shape.isNull():
                if shape.isValid():
                    if shape.Solids:
                        if not self.isIdentity(placement):
                            obj.Placement = placement
                        obj.Shape = shape
        # self.computeAreas(obj)

    def getPresets(self, obj, presetfiles=presetfiles):
        pkey = type(obj.Proxy).__name__
        updated = lib_cache.updated(pkey)
        if updated:
            presetnames = lib_cache.presetnames(pkey)
            presets = lib_cache.presets(pkey)
        else:
            presets = cableProfile.readCablePresets(presetfiles)
            presetnames = []
            for p in presets:
                presetnames.append(f"{p[3]}_{p[1]}")
            presetnames.sort()
            presetnames = ["Customized"] + presetnames
            lib_cache.setPresetnames(pkey, presetnames)
            lib_cache.setPresets(pkey, presets)
            lib_cache.setUpdated(pkey, True)
        return presetnames, presets

    def setPreset(self, obj, preset, pnames=[], pvalues=[]):
        try:
            if preset != obj.Preset:
                presetnames, presets = self.getPresets(obj)
                if preset in presetnames:
                    self.updatePresetEnumeration(obj, [preset])
                    obj.Preset = preset
        except ValueError:
            FreeCAD.Console.PrintError(obj.Label,
                                       f"Preset {preset} does not exist!\n")
            if obj.Preset is None:
                obj.Preset = "Customized"
        if preset == "Customized" and len(pnames) == len(pvalues):
            try:
                for p in zip(pnames, pvalues):
                    if getattr(obj, p[0]) != p[1]:
                        setattr(obj, p[0], p[1])
            except (AttributeError, ValueError):
                FreeCAD.Console.PrintError(
                    obj, f"Can't set {p[0]} with value: {p[1]}")

    def updatePresetEnumeration(self, obj, new_presetnames):
        if "Customized" not in new_presetnames:
            new_presetnames = ["Customized"] + new_presetnames
        curr_presetnames = obj.getEnumerationsOfProperty("Preset")
        if new_presetnames != curr_presetnames:
            obj.Preset = new_presetnames

    def setPropertyPresetInLibrary(self, obj):
        if hasattr(obj, "PresetInLibrary"):
            if obj.Preset == "Customized":
                obj.PresetInLibrary = False
                return
            presetnames, _ = self.getPresets(obj)
            if obj.Preset in presetnames:
                if not obj.PresetInLibrary:
                    obj.PresetInLibrary = True
            else:
                if obj.PresetInLibrary:
                    obj.PresetInLibrary = False

    def updatePropertiesFromPreset(self, obj, presets):
        return

    def process_multishape_STEP(self, data):
        """Function processes list of tuples (shape, colors) obtained from
        step file. It makes single compound of all shapes and  puts all colors
        into single list.
        Returns tuple (shape, list of colors)
        """
        shapes = []
        colors = []
        for pair in data:
            obj = pair[0]
            shape = obj.Shape.copy()
            # Adjusting the shape's position
            # based on its global position in the STEP tree.
            # Assumption: STEP tree does not contain links.
            pl_global = obj.getGlobalPlacement()
            pl_local_inversed = obj.Placement.inverse()
            shape.transformShape(pl_local_inversed.toMatrix())
            shape.transformShape(pl_global.toMatrix())
            if len(pair[1]) == 1:
                color = len(shape.Faces)*pair[1]
            else:
                color = pair[1]
            shapes.append(shape)
            colors.extend(color)
        return Part.makeCompound(shapes), colors

    def readExtShape(self, obj, filename, libdirs=libdirs):
        """Function reads object shape and colors from step file.
        Returns tuple (shape, list of colors)
        """
        fullname = None
        for libdir in libdirs:
            fullpath = os.path.join(libdir, filename)
            if os.path.exists(fullpath):
                fullname = fullpath
                break
        if fullname is None:
            FreeCAD.Console.PrintError(
                obj.Label, f"File loading error {filename}. " +
                "File not found in library\n")
            return Part.Shape(), []
        # ImportGui.insert(fullname, FreeCAD.ActiveDocument.Name)
        # objlist = App.ActiveDocument.findObjects(Label='...')
        oldobjlst = FreeCAD.ActiveDocument.Objects
        data = Import.insert(fullname, FreeCAD.ActiveDocument.Name)
        if data is not None:
            # imported STEP has colors
            if len(data) == 1:
                # STEP is a single shape
                sh = data[0][0].Shape.copy()
                sh_colors = data[0][1]
            else:
                # STEP is a group of shapes
                sh, sh_colors = self.process_multishape_STEP(data)
        else:
            # imported STEP has no colors
            sh = Part.read(fullname)
            sh_colors = []
        newobjlst = FreeCAD.ActiveDocument.Objects
        dellist = [n for n in set(newobjlst)-set(oldobjlst)
                   if n.TypeId in ['Part::Feature', 'App::Part']]
        for el in dellist:
            FreeCAD.ActiveDocument.removeObject(el.Name)
        return sh, sh_colors

    def readExtData(self, obj, filename, libdirs=libdirs):
        """Function reads data: shape offset, terminals, snap lines
        from csv file.
        Returns dict
        """
        fullname = None
        for libdir in libdirs:
            fullpath = os.path.join(libdir, filename)
            if os.path.exists(fullpath):
                fullname = fullpath
                break
        if fullname is None:
            FreeCAD.Console.PrintError(
                obj.Label, f"File loading error {filename}. " +
                "File not found in library\n")
            return {}
        rawdata = cableProfile.readCablePresets([fullname])
        terminals = []
        extshape = []
        snaplines = []
        for d in rawdata:
            if d[2] == "ExtShape":
                offset = FreeCAD.Vector(d[4], d[5], d[6])
                rotation = FreeCAD.Rotation(d[7], d[8], d[9])
                pl = FreeCAD.Placement(offset, rotation)
                extshape.append((pl,))
            elif d[2] == "Terminal":
                offset = FreeCAD.Vector(d[4], d[5], d[6])
                rotation = FreeCAD.Rotation(d[7], d[8], d[9])
                pl = FreeCAD.Placement(offset, rotation)
                terminals.append((pl, d[10], d[11], d[12], d[1]))
            elif d[2] in ["SnapLines", "SupportLines"]:
                offset = FreeCAD.Vector(d[4], d[5], d[6])
                rotation = FreeCAD.Rotation(d[7], d[8], d[9])
                pl = FreeCAD.Placement(offset, rotation)
                snap_name = d[1]
                snaplines.append((pl, snap_name))
        data = {"ExtShape": extshape, "Terminal": terminals,
                "SnapLines": snaplines}
        return data

    def makeTerminalChildObjects(self, obj):
        terminals = self.findTerminals(obj)
        nr = obj.NumberOfTerminals
        if terminals:
            for t in terminals:
                FreeCAD.ActiveDocument.removeObject(t.Name)
        terminals = []
        for i in range(nr):
            child_obj = cableTerminal.makeCableTerminal()
            # Set parent container if obj has StdPart parent container
            parent = wireutils.getStdPartParent(obj)
            if parent is not None:
                parent.addObject(child_obj)
            child_obj.Label = f"{obj.Label}_Term{i+1:03}"
            child_obj.ParentElement = obj
            child_obj.AttachmentSupport = [(obj, ('',))]
            terminals.append(child_obj)
        self.Terminals = terminals
        self.adjustTerminals(obj)

    def updateNumberOfTerminals(self, obj):
        self.Terminals = self.findTerminals(obj)
        if hasattr(obj, "NumberOfTerminals") \
           and len(self.Terminals) != obj.NumberOfTerminals:
            terminals = self.Terminals
            nr = obj.NumberOfTerminals
            if len(terminals) > nr:
                for t in terminals[nr:]:
                    FreeCAD.ActiveDocument.removeObject(t.Name)
                terminals = terminals[:nr]
            elif len(terminals) < nr:
                for i in range(len(terminals), nr):
                    child_obj = cableTerminal.makeCableTerminal()
                    child_obj.Label = f"{obj.Label}_Term{i+1:03}"
                    child_obj.ParentElement = obj
                    child_obj.AttachmentSupport = [(obj, ('',))]
            self.Terminals = self.findTerminals(obj)
            self.adjustTerminals(obj)

    def adjustTerminals(self, obj):
        self.updateTerminalsParameters(obj)

    def changeTerminalLabels(self, obj):
        self.Terminals = self.findTerminals(obj)
        if self.Terminals and hasattr(obj, "UsePinNameInLabels"):
            for nr, t in enumerate(self.Terminals):
                if obj.UsePinNameInLabels:
                    label = f"{obj.Label}_{t.PinName}"
                else:
                    label = f"{obj.Label}_Term{nr+1:03}"
                if not label == t.Label:
                    t.Label = label

    def updateTerminalsParameters(self, obj):
        # Default terminal update. Can be overwritten by child class
        return

    def makeSnapLinesChildObjects(self, obj):
        snaplines = self.findSnapLines(obj)
        nr = obj.NumberOfSnapLines
        if snaplines:
            for snap in snaplines:
                FreeCAD.ActiveDocument.removeObject(snap.Name)
        snaplines = []
        for i in range(nr):
            child_obj = FreeCAD.ActiveDocument.addObject(
                "Part::FeaturePython", "CableSnapLines")
            # Set parent container if obj has StdPart parent container
            parent = wireutils.getStdPartParent(obj)
            if parent is not None:
                parent.addObject(child_obj)
            cableSupport.ExtSnapLines(child_obj)
            if FreeCAD.GuiUp:
                cableSupport.ViewProviderExtSnapLines(child_obj.ViewObject)
            child_obj.Label = f"{obj.Label}_SnapLines{i+1:03}"
            child_obj.ParentElement = obj
            child_obj.Lines = Part.Shape()
            child_obj.AttachmentSupport = [(obj, ('',))]
            snaplines.append(child_obj)
        self.SnapLines = snaplines
        self.adjustSnapLines(obj)

    def updateNumberOfSnapLines(self, obj):
        self.SnapLines = self.findSnapLines(obj)
        if hasattr(obj, "NumberOfSnapLines") \
           and len(self.SnapLines) != obj.NumberOfSnapLines:
            snaplines = self.SnapLines
            nr = obj.NumberOfSnapLines
            if len(snaplines) > nr:
                for s in snaplines[nr:]:
                    FreeCAD.ActiveDocument.removeObject(s.Name)
            elif len(snaplines) < nr:
                for i in range(len(snaplines), nr):
                    child_obj = FreeCAD.ActiveDocument.addObject(
                        "Part::FeaturePython", "CableSnapLines")
                    # Set parent container if obj has StdPart parent container
                    parent = wireutils.getStdPartParent(obj)
                    if parent is not None:
                        parent.addObject(child_obj)
                    cableSupport.ExtSnapLines(child_obj)
                    if FreeCAD.GuiUp:
                        cableSupport.ViewProviderExtSnapLines(
                            child_obj.ViewObject)
                    child_obj.Label = f"{obj.Label}_SnapLines{i+1:03}"
                    child_obj.ParentElement = obj
                    child_obj.Lines = Part.Shape()
                    child_obj.AttachmentSupport = [(obj, ('',))]
            self.SnapLines = self.findSnapLines(obj)
            self.adjustSnapLines(obj)

    def adjustSnapLines(self, obj):
        self.SnapLines = self.findSnapLines(obj)
        for snap in self.SnapLines:
            shape3d = snap.Shape3d if hasattr(snap, "Shape3d") else False
            snap_lines = self.makeSnapLines(obj, shape3d)
            if not self.sameShapes(snap_lines, snap.Lines) \
               or len(snap_lines.Edges) > 4:
                snap.Lines = snap_lines

    def changeSnapLinesLabels(self, obj):
        self.SnapLines = self.findSnapLines(obj)
        if self.SnapLines and hasattr(obj, "UseSnapNameInLabels"):
            for nr, s in enumerate(self.SnapLines):
                if obj.UseSnapNameInLabels:
                    label = f"{obj.Label}_{s.SnapName}"
                else:
                    label = f"{obj.Label}_SnapLines{nr+1:03}"
                if not label == s.Label:
                    s.Label = label

    def makeSnapLines(self, obj, shape3d=False):
        # default snap lines cross. Can be overwritten by child class
        x0 = 0
        y0 = 0
        z0 = 0
        x = y = z = 5.0
        cross = [(x0, y0, z0),
                 (x0+x, y0, z0),
                 (x0-x, y0, z0),
                 (x0, y0+y, z0),
                 (x0, y0-y, z0)]
        if shape3d:
            cross.extend([
                (x0, y0, z0+z),
                (x0, y0, z0-z)
                ])
        v = []
        for c in cross:
            v.append(FreeCAD.Vector(*c))
        lines = []
        lines.append(Part.LineSegment(v[0], v[3]))
        lines.append(Part.LineSegment(v[0], v[2]))
        lines.append(Part.LineSegment(v[0], v[4]))
        lines.append(Part.LineSegment(v[0], v[1]))
        if shape3d:
            lines.append(Part.LineSegment(v[0], v[5]))
            lines.append(Part.LineSegment(v[0], v[6]))
        s = Part.Shape(lines)
        return s

    def updatePropertyStatusForBase(self, obj, plist, param, mode=1):
        if obj.Base is not None:
            switch = "-" if mode == 1 else ""
        else:
            switch = "" if mode == 1 else "-"
        for p in plist:
            if hasattr(obj, p):
                obj.setPropertyStatus(p, switch + param)

    def findTerminals(self, obj):
        tlist = []
        for p in obj.InList:
            if hasattr(p, "Proxy") and \
               type(p.Proxy).__name__ == "CableTerminal":
                if p not in tlist:
                    tlist.append(p)
        return tlist

    def findSnapLines(self, obj):
        tlist = []
        for p in obj.InList:
            if hasattr(p, "Proxy") and \
               type(p.Proxy).__name__ == "ExtSnapLines":
                if p not in tlist:
                    tlist.append(p)
        return tlist

    def sameShapes(self, sh1, sh2):
        """Compares shapes for equality.
        Returns True if shapes are equal, False otherwise.
        Warning: comparison is not 100% effective
        """
        if len(sh1.Solids) != len(sh2.Solids):
            return False
        nr_of_solids = len(sh1.Solids)
        if nr_of_solids < 1:
            if sh1.dumps() == sh2.dumps():
                return True
            sign1 = (sh1.MemSize, round(sh1.Length, 5) if not sh1.isNull()
                     else 0)
            sign2 = (sh2.MemSize, round(sh2.Length, 5) if not sh2.isNull()
                     else 0)
            if not sign1 == sign2:
                return False
        for i in ["Faces", "Edges", "Vertexes"]:
            if len(getattr(sh1, i)) != len(getattr(sh2, i)):
                return False
        for i in range(nr_of_solids):
            s1 = sh1.Solids[i]
            s2 = sh2.Solids[i]
            sign1 = (s1.ShapeType, round(s1.Volume, 5), round(s1.Area, 5),
                     round(s1.Length, 5))
            sign2 = (s2.ShapeType, round(s2.Volume, 5), round(s2.Area, 5),
                     round(s2.Length, 5))
            if not sign1 == sign2:
                return False
        return True


class ViewProviderBaseElement(ArchComponent.ViewProviderComponent):
    """A View Provider for the ArchCableBaseElement object
    """
    def __init__(self, vobj):
        ArchComponent.ViewProviderComponent.__init__(self, vobj)

    def claimChildren(self):
        c = ArchComponent.ViewProviderComponent.claimChildren(self)
        if self.Object.ClaimChildren:
            terminals = self.Object.Proxy.findTerminals(self.Object)
            snaplines = self.Object.Proxy.findSnapLines(self.Object)
            if terminals:
                c.extend(terminals)
            if snaplines:
                c.extend(snaplines)
        return c

    def updateData(self, obj, prop):
        # FreeCAD.Console.PrintMessage(obj.Label, f"vobj updateData: {prop}\n")
        ArchComponent.ViewProviderComponent.updateData(self, obj, prop)
        if prop in ["ExtColor", "Material"]:
            if getattr(obj.ViewObject, "UseMaterialColor", True) and \
               obj.Material:
                # process colors with Materials and separation by obj.ExtColor
                self.colorize(obj)
            else:
                # process colors without Materials directly from obj.ExtColor
                self.colorize_without_material(obj)
        if prop in ["Shape"]:
            if len(obj.ViewObject.ShapeAppearance) != len(obj.Shape.Faces):
                if getattr(obj.ViewObject, "UseMaterialColor", True) and \
                   obj.Material:
                    self.colorize(obj)
                else:
                    self.colorize_without_material(obj)

    def onChanged(self, vobj, prop):
        if prop == "UseMaterialColor":
            if vobj.UseMaterialColor and vobj.Object.Material:
                # clear Shape Apperiance reload Material
                vobj.ShapeAppearance = (FreeCAD.Material(),)
                m = vobj.Object.Material
                vobj.Object.Material = m
                self.colorize(vobj.Object)
            else:
                self.colorize_without_material(vobj.Object)
        ArchComponent.ViewProviderComponent.onChanged(self, vobj, prop)

    def colorize(self, obj, force=False):
        def _sort_mat(col_list):
            l_cols = list(set(col_list))
            v = [col_list.count(i) for i in l_cols]
            p = sorted(zip(l_cols, v), key=lambda x: x[1], reverse=True)
            return [i[0] for i in p]

        def _get_mat_assignments(col_list):
            sorted_cols = _sort_mat(col_list)
            m_as = []
            for a in sorted_cols:
                idxs = [i for i, val in enumerate(col_list) if val == a]
                m_as.append(idxs)
            return m_as

        def _get_flat_list(obj, mat, m_as):
            if len(mat) != len(m_as):
                FreeCAD.Console.PrintError(
                    obj.Label, f"The MultiMaterial <{obj.Material.Label}> " +
                    f"should have {len(m_as)} materials, not {len(mat)}\n")
                return None
            lmax = sum([len(i) for i in m_as])
            matlist = [mat[0]]*lmax
            for midx, m in enumerate(mat[1:]):
                for f in m_as[midx]:
                    matlist[f] = m
            return matlist

        def _convert_materials(matlist):
            new_mlist = []
            for m in matlist:
                new_m = FreeCAD.Material(DiffuseColor=m.Color,
                                         Transparency=m.Transparency/100.0)
                new_mlist.append(new_m)
            return new_mlist

        # FreeCAD.Console.PrintMessage(obj.Label, "BE vobj colorize\n")

        # colorize with single material
        ArchComponent.ViewProviderComponent.colorize(self, obj, force)

        # colorize according to ExtColor schema
        if hasattr(obj, "ExtColor") and obj.ExtColor and \
           hasattr(obj, "Material") and hasattr(obj.Material, "Materials"):
            mat_assign = _get_mat_assignments(obj.ExtColor)
            mats = _convert_materials(obj.Material.Materials)
            sapp = _get_flat_list(obj, mats, mat_assign)
            if sapp is not None:
                if not self.shapeAppearanceIsSame(
                   obj.ViewObject.ShapeAppearance, sapp):
                    obj.ViewObject.ShapeAppearance = sapp

        # colorize first solid with 1 material, the rest with 2 material
        elif hasattr(obj, "Material") and hasattr(obj.Material, "Materials"):
            mats = _convert_materials(obj.Material.Materials)
            nr_of_s1_faces = len(obj.Shape.Solids[0].Faces)
            nr_of_all_faces = len(obj.Shape.Faces)
            sapp = []
            for i in range(nr_of_s1_faces):
                sapp.append(mats[0])
            for i in range(nr_of_s1_faces, nr_of_all_faces):
                sapp.append(mats[1])
            if sapp is not None:
                if not self.shapeAppearanceIsSame(
                   obj.ViewObject.ShapeAppearance, sapp):
                    obj.ViewObject.ShapeAppearance = sapp

    def colorize_without_material(self, obj):
        if obj.Base is not None:
            if hasattr(obj.Base.ViewObject, "ShapeAppearance") \
               and not obj.Base.isDerivedFrom("App::Part"):
                sapp = obj.Base.ViewObject.ShapeAppearance
            else:
                sapp = self.getColorsFromStdPart(obj.Base)
        elif hasattr(obj, "ExtColor") and obj.ExtColor:
            # FreeCAD.Console.PrintMessage(obj.Label, f"BE color w/o mat.\n")
            # obsolete: obj.ViewObject.DiffuseColor = obj.ExtColor
            colors_set = set(obj.ExtColor)
            materials = []
            ver = FreeCAD.Version()
            fc_ver = f"{ver[0]}.{ver[1]}"
            for c in colors_set:
                m = FreeCAD.Material()
                m.DiffuseColor = c
                if fc_ver == "1.0":
                    # FreeCAD v1.0.x
                    m.Transparency = c[3]
                else:
                    # FreeCAD newer then v1.0.x
                    m.Transparency = 1.0 - c[3]
                materials.append(m)
            sapp = []
            palette = [m.DiffuseColor for m in materials]
            for color in obj.ExtColor:
                i = palette.index(color)
                sapp.append(materials[i])
        else:
            # FreeCAD.Console.PrintMessage("color w/o mat. w/o ExtColor\n")
            sapp = (FreeCAD.Material(),)
        if not self.shapeAppearanceIsSame(obj.ViewObject.ShapeAppearance,
                                          sapp):
            obj.ViewObject.ShapeAppearance = sapp

    def getColorsFromStdPart(self, base):
        """Get shape appearance from Std_Part.
        It is searched recursively if it includes other Std_Part containers.
        """
        child_mats = []
        children = getattr(base, "Group", [])
        for ch in children:
            if hasattr(ch, "Shape") and not ch.Shape.isNull() \
               and ch.ViewObject.isVisible():
                if ch.isDerivedFrom("App::Part"):
                    ch_sapp = self.getColorsFromStdPart(ch)
                else:
                    ch_sapp = ch.ViewObject.ShapeAppearance
                    if len(ch_sapp) == 1:
                        ch_sapp = ch_sapp * len(ch.Shape.Faces)
                child_mats.extend(list(ch_sapp))
        child_mats = tuple(child_mats)
        if not child_mats:
            child_mats = (FreeCAD.Material(),)
        return child_mats

    def shapeAppearanceIsSame(self, sapp1, sapp2):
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

        if len(sapp1) != len(sapp2):
            return False
        for sapp_mat1, sapp_mat2 in zip(sapp1, sapp2):
            if not _shapeAppearanceMaterialIsSame(sapp_mat1, sapp_mat2):
                return False
        return True

    def setEditBase(self, vobj, mode, task_panel=None, undo_text=""):
        # this is a base for child class setEdit method
        if mode != 0:
            return None
        FreeCAD.ActiveDocument.openTransaction(
            translate("Cables", undo_text))
        panel = task_panel(vobj.Object)
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.doCommand(
            f"obj = FreeCAD.activeDocument().getObject('{vobj.Object.Name}')")
        FreeCADGui.Control.showDialog(panel)
        return True

    def unsetEdit(self, vobj, mode):
        if mode != 0:
            return None
        FreeCADGui.Control.closeDialog()
        return True


def makeBaseElement(name=None):
    if not FreeCAD.ActiveDocument:
        FreeCAD.Console.PrintError(translate(
            "Cables", "No active document. Aborting") + "\n")
        return
    obj = FreeCAD.ActiveDocument.addObject("Part::FeaturePython",
                                           "CableBaseElement")
    obj.Label = name if name else translate("Cables", "CableBaseElement")
    BaseElement(obj)
    if FreeCAD.GuiUp:
        ViewProviderBaseElement(obj.ViewObject)


class PresetsFromLibrary:
    """It keeps a copy of presets from library
    """
    def __init__(self):
        self._presetnames = {}
        self._presets = {}
        self._updated = {}

    def presetnames(self, pkey):
        presetnames = self._presetnames.get(pkey)
        if presetnames is None:
            return []
        return presetnames

    def presets(self, pkey):
        presets = self._presets.get(pkey)
        if presets is None:
            return []
        return presets

    def updated(self, pkey):
        updated = self._updated.get(pkey)
        if updated is None:
            return False
        else:
            return updated

    def setPresets(self, pkey, data):
        self._presets[pkey] = data

    def setPresetnames(self, pkey, data):
        self._presetnames[pkey] = data

    def setUpdated(self, pkey, bool_value):
        self._updated[pkey] = bool_value

    def reset(self):
        for key in self._updated.keys():
            self._updated[key] = False


lib_cache = PresetsFromLibrary()
