"""Hexapod_Leg creates a 3 DOF robotic leg: coxa (yaw), femur (pitch), tibia (pitch), with IK/FK.

Every servo rotates on one axis only (coxa local Y, femur/tibia local Z), so the IK/FK blend is a plain
blend of three scalar angles: exact and flip-free.
    IK: coxa yaw from the 'ik_tip' ctrl position (angleBetween), femur/tibia by an ikRPsolver whose pole
        is parented under the coxa, so the knee always stays in the coxa vertical plane.
    FK: one ctrl per servo, only the servo axis is free.
Ctrl shapes and naming follow CA_Arm ('ik_tip' box, 'fk_*' squares, 'ik_fk_switch' cross).
"""

import maya.cmds as mc
import maya.api.OpenMaya as om

from arise.data_types import node_data
from arise.utils.matrix_utils import matrix_constraint
from arise.utils.modules_utils import create_grps, update_ctrls

MAYA_VERSION = 2022  # the version of maya from which this module supports.
AUTHOR = "Lorenzo Argentieri"  # name of person who created this module.
RIG_CATEGORY = "All"  # either 'Basic', 'Cartoon', 'Vfx', 'Game' or 'All'.
RIG_TYPE = "All"  # Biped, Car, Quadruped, ..., All.
TAGS = ["hexapod", "robot", "leg", "mechanical", "ik", "fk", "servo", "3dof", "spider"]
TOOL_TIP = "3 DOF robotic leg (coxa yaw, femur pitch, tibia pitch) with IK/FK, for hexapods and multi-legged robots."

SEGMENTS = ["coxa", "femur", "tibia"]
SERVO_AXIS = {"coxa": "Y", "femur": "Z", "tibia": "Z"}
TRANSFORM_ATTRS = ["{0}{1}".format(attr, axis) for attr in ["translate", "rotate", "scale"] for axis in "XYZ"]

node_data.NodeData.update_ctrls = update_ctrls


def frame_matrix(x_axis, normal, pos):
    """Return a world matrix (16 floats) with X along 'x_axis', Z along 'normal', at 'pos'. """
    x_axis = x_axis.normal()
    y_axis = (normal ^ x_axis).normal()
    return [x_axis.x, x_axis.y, x_axis.z, 0, y_axis.x, y_axis.y, y_axis.z, 0,
            normal.x, normal.y, normal.z, 0, pos.x, pos.y, pos.z, 1]


def xyz(vector):
    """MVector -> [x, y, z] list (what IoTransform expects). """
    return [vector.x, vector.y, vector.z]


class Hexapod_Leg(node_data.NodeData):
    """Hexapod_Leg creates a 3 DOF robotic leg with IK/FK. """
    sort_priority = 1000

    def __init__(self, parent, docs, icon, module_dict):
        node_data.NodeData.__init__(self, parent=parent, icon=icon, docs=docs, module_dict=module_dict)

    def attributes_creation(self):
        """Here you add the module attributes. """
        self.add_collapsible_layout(title="Settings", shown=True)
        self.ctrls_scale_attr = self.add_float_attribute(
            name="Ctrls Scale",
            default_value=1.0,
            min_value=0.01,
            max_value=100,
            annotation="Scale all the node's ctrls.",
            button=[
                self.update_ctrls,
                "Update",
                "resources/icons/sync_icon.png",
                "If the ctrls exist in the Maya scene, their shapes will update without requiring a rebuild.",
            ],
        )
        self.switch_offset_attr = self.add_xyz_attribute(
            name="Switch Ctrl Offset",
            default_value=[1.5, 0, 0],
            annotation=(
                "Position of 'ik_fk_switch' ctrl from the foot tip, in the leg frame:\n"
                "X = along the leg (outwards), Y = up, Z = side. Multiplied by 'Ctrls Scale'."
            ),
        )
        self.is_skinning_attr = self.add_boolean_attribute(
            name="Skinning Joints",
            default_value=True,
            annotation="Tag coxa, femur and tibia joints as skinning joints.",
        )
        self.close_layout()

        self.add_collapsible_layout(title="Servo Limits", shown=False)
        self.limits_attr = self.add_boolean_attribute(
            name="Apply Limits",
            default_value=False,
            annotation="Servo ranges (degrees from guide pose) on FK ctrls and skinning joints. IK ignores them.",
        )
        self.limit_attrs = {}
        for seg, (low, high) in zip(SEGMENTS, [(-60, 60), (-90, 90), (-120, 60)]):
            self.limit_attrs[seg] = [
                self.add_float_attribute(name="{0} {1}".format(seg.title(), side), default_value=value,
                                         min_value=-180, max_value=180)
                for side, value in [("Min", low), ("Max", high)]
            ]
        self.close_layout()

        self.add_separator(title="Connections")
        self.driven_root_attr = self.add_driven_attribute(name="Root Input", annotation="Body the leg mounts on.")
        self.driven_ik_tip_attr = self.add_driven_attribute(
            name="IK Tip Input", annotation="Space of the 'ik_tip' ctrl (ground, step ctrl...). Unconnected = world.",
        )
        self.driver_tip_attr = self.add_driver_attribute(name="Tip Output", annotation="Foot tip.")

    def evaluate_creation_methods(self):  # REIMPLEMENTED!
        """Reimplemented to enable/disable attrs. """
        for attrs in self.limit_attrs.values():
            for attr in attrs:
                attr.set_disabled(not self.limits_attr.value)

        node_data.NodeData.evaluate_creation_methods(self)

    def guides_creation(self):
        """Create guides. Only the leg layout is free, orientations are automatic.

        'coxa' is an aim guide: it aims at 'femur' with its side pin pointing to the scene up axis, so its
        frame is X = up (yaw axis), Y = leg direction, Z = pitch axis. 'femur', 'tibia' and 'foot' only move;
        'tibia' and 'foot' copy the coxa orientation, so they stay aligned with it (foot flat on the ground).
        """
        z_up = mc.upAxis(q=True, axis=True) == "z"
        self.coxa_guide = self.add_aim_guide(
            name="coxa",
            translation=[2, 0, 4] if z_up else [2, 4, 0],
            side_pin_rotation=[0, -90, 0] if z_up else [0, 0, 90],  # side pin (+X) -> scene up.
        )

        # femur is the coxa aim target: it can't copy the coxa orientation (dependency cycle), so it gets a
        # sphere, which reads the same from any orientation.
        layout = [
            ("femur", [3, 4, 0], "sphere", [0, 0, 0], False),
            ("tibia", [6, 5.5, 0], "circle", [90, 0, 0], True),  # circle around the servo (pitch) axis.
            ("foot", [7, 0, 0], "square_with_arrow", [0, -90, -90], True),  # flat on the ground, arrow along the leg.
        ]
        guides = []
        for name, pos, shape, rotate_offset, follow_coxa in layout:
            guide = self.add_multi_parents_guide(
                name=name,
                translation=[pos[0], pos[2], pos[1]] if z_up else pos,
                rotation=[0, -90, -90] if z_up else [0, 180, -90],  # = coxa default frame (orient keeps offset).
            )
            guide.parent = self.coxa_guide
            if follow_coxa:
                guide.orient_weights = [[self.coxa_guide, 1.0]]
            guide.lock_rotation = True
            guide.shape = shape
            guide.rotate_offset = rotate_offset
            guide.visual_parent = guides[-1] if guides else self.coxa_guide
            guides.append(guide)

        self.femur_guide, self.tibia_guide, self.foot_guide = guides
        self.coxa_guide.aim_at = self.femur_guide

    def joints_creation(self):
        """Declare the skinning chain and the IK helper chain. """
        skin = self.is_skinning_attr.value
        self.jnts = [
            self.add_joint(name="coxa", skinning_jnt=skin, radius=0.5),
            self.add_joint(name="femur", skinning_jnt=skin, radius=0.5),
            self.add_joint(name="tibia", skinning_jnt=skin, radius=0.5),
            self.add_joint(name="tip", skinning_jnt=False, radius=0.3),
        ]
        for jnt, parent in zip(self.jnts[1:], self.jnts[:-1]):
            jnt.parent_tag = parent

        self.ik_jnts = [self.add_joint(name="ik_{0}".format(name), skinning_jnt=False, radius=0.3)
                        for name in SEGMENTS + ["tip"]]

    def ctrls_creation(self):
        """Declare the ctrls (shapes from CA_Arm). """
        scale_mult = self.ctrls_scale_attr.value

        self.ik_tip_ctrl = self.add_ctrl(name="ik_tip", shape="box", up_orient="+Y", size=[s * scale_mult for s in (1.0, 0.25, 0.8)])
        for attr in TRANSFORM_ATTRS[3:]:
            self.ik_tip_ctrl.add_locked_hidden_attr(attr)

        self.fk_ctrls = [self.add_ctrl(name="fk_{0}".format(seg), shape="square", up_orient="+Y",
                                       size=size * scale_mult)
                         for seg, size in zip(SEGMENTS, [1.2, 1.0, 0.9])]
        for seg, ctrl in zip(SEGMENTS, self.fk_ctrls):
            for attr in TRANSFORM_ATTRS:
                if attr != "rotate" + SERVO_AXIS[seg]:
                    ctrl.add_locked_hidden_attr(attr)

        self.switch_ctrl = self.add_ctrl(name="ik_fk_switch", shape="cross", up_orient="-Z", size=0.4 * scale_mult)
        for attr in TRANSFORM_ATTRS:
            self.switch_ctrl.add_hidden_attr(attr)

    def maya_attrs_creation(self):
        """Declare the switch attr so 'AttributesSettings' can set it (Arise 1.09+). """
        if hasattr(self.switch_ctrl, "add_maya_attr"):
            self.switch_ctrl.add_maya_attr(name="ik_fk_switch", attr_type="float", default_value=0, min=0, max=1)

    def rig_creation(self):
        """Using the attributes values, guides, joints, and ctrls, build the rig. """
        jnts_grp, ik_jnts_grp, ctrls_grp, ik_tip_space_grp, output_tip_grp, helpers_grp = create_grps(
            self, ["jnts_grp", "ik_jnts_grp", "ctrls_grp", "ik_tip_space_grp", "output_tip_grp", "helpers_grp"],
        )
        self.driven_root_attr.set_maya_object([jnts_grp, ctrls_grp])
        self.driven_ik_tip_attr.set_maya_object(ik_tip_space_grp)
        self.driver_tip_attr.set_maya_object(output_tip_grp)
        helpers_grp.set_visibility(False)

        # --- leg frame: yaw axis = scene up, leg direction = coxa -> femur (on the ground plane).
        # Guides are projected on that vertical plane: the servo chain is always planar.
        up = om.MVector(0, 0, 1) if mc.upAxis(q=True, axis=True) == "z" else om.MVector(0, 1, 0)
        guides = [self.coxa_guide, self.femur_guide, self.tibia_guide, self.foot_guide]
        points = [om.MVector(*guide.world_transformations["translate"]) for guide in guides]

        forward = points[1] - points[0]
        if (forward - up * (forward * up)).length() < 1e-6:
            forward = points[3] - points[0]
        forward = (forward - up * (forward * up)).normal()
        normal = (forward ^ up).normal()  # pitch axis.
        points = [point - normal * ((point - points[0]) * normal) for point in points]
        coxa, femur, tibia, foot = points

        matrices = [
            frame_matrix(forward, normal, coxa),
            frame_matrix(tibia - femur, normal, femur),
            frame_matrix(foot - tibia, normal, tibia),
            frame_matrix(foot - tibia, normal, foot),
        ]
        for grp in [jnts_grp, ctrls_grp]:
            grp.set_matrix(matrices[0])

        # IK helper chain lives in its own hidden grp (Arise drives the joints display attrs).
        ik_jnts_grp.parent_relative(jnts_grp)
        ik_jnts_grp.set_visibility(False)

        # --- chains.
        skin = [jnt.pointer for jnt in self.jnts]
        ik = [jnt.pointer for jnt in self.ik_jnts]
        for chain, parent_grp in [(skin, jnts_grp), (ik, ik_jnts_grp)]:
            for jnt, matrix in zip(chain, matrices):
                jnt.set_matrix(matrix)
            chain[0].parent(parent_grp)
            for jnt, parent in zip(chain[1:], chain[:-1]):
                jnt.parent(parent)
            mc.makeIdentity(str(chain[0]), apply=True, rotate=True)

        foot_matrix = frame_matrix(forward, normal, foot)  # flat on the ground plane, facing the leg direction.
        ik_angles = self._ik_setup(ik, ik_tip_space_grp, jnts_grp, helpers_grp, foot_matrix, up,
                                   (tibia - femur).length())
        fk_angles = self._fk_setup(matrices, ctrls_grp)
        offset_x, offset_y, offset_z = [value * self.ctrls_scale_attr.value for value in self.switch_offset_attr.value]
        switch_matrix = frame_matrix(forward, normal, foot + forward * offset_x + up * offset_y + normal * offset_z)
        switch_attr = self._switch_setup(skin, ik_angles, fk_angles, ctrls_grp, switch_matrix)

        # --- skinning joints: only the servo axis moves.
        for seg, jnt in zip(SEGMENTS, skin):
            for axis in "XYZ":
                if axis != SERVO_AXIS[seg]:
                    jnt.lock_attr("rotate" + axis)
            if self.limits_attr.value:
                self._apply_limit(jnt, seg)

        output_tip_grp.match_transformation_to(str(skin[3]))
        matrix_constraint(skin[3], output_tip_grp, maintain_offset=False)
        return True

    def _ik_setup(self, ik, ik_tip_space_grp, jnts_grp, helpers_grp, foot_matrix, up, femur_length):
        """Coxa yaw + 2 bones IK. Returns the IK servo angles attrs. """
        ik_tip = self.ik_tip_ctrl.pointer
        ik_tip.offset_grp.parent_relative(ik_tip_space_grp)
        ik_tip.offset_grp.set_matrix(foot_matrix)
        ik_tip.offset_grp.set_scale([1, 1, 1])

        # coxa yaw: angle on the coxa plane between the leg forward axis and the ik_tip position.
        target = create_grps(self, ["ik_target_grp"])[0]
        target.parent_relative(jnts_grp)
        target.point_constraint_to([str(ik_tip)], maintainOffset=False)

        yaw = mc.createNode("angleBetween", name="{0}_coxa_yaw".format(self.name))
        mc.setAttr(yaw + ".vector1", 1, 0, 0, type="double3")
        mc.setAttr(yaw + ".vector2Y", 0)
        mc.connectAttr(target.attr("translateX"), yaw + ".vector2X")
        mc.connectAttr(target.attr("translateZ"), yaw + ".vector2Z")
        mc.connectAttr(yaw + ".eulerY", ik[0].attr("rotateY"))

        # femur/tibia: planar IK. Pole under the coxa -> knee never leaves the coxa plane.
        handle, effector = mc.ikHandle(startJoint=str(ik[1]), endEffector=str(ik[3]), solver="ikRPsolver",
                                       name="{0}_ik_handle".format(self.name))
        mc.rename(effector, "{0}_ik_effector".format(self.name))
        handle = mc.parent(handle, str(helpers_grp))[0]
        mc.pointConstraint(str(ik_tip), handle)

        pole = create_grps(self, ["ik_pole_grp"])[0]
        pole.set_translation(xyz(om.MVector(*ik[2].get_translation()) + up * femur_length))
        pole.parent(ik[0])
        mc.poleVectorConstraint(str(pole), handle)

        ik_tip.add_attr("twist", attributeType="float", keyable=True)
        mc.connectAttr(ik_tip.attr("twist"), handle + ".twist")

        return [jnt.attr("rotate" + SERVO_AXIS[seg]) for seg, jnt in zip(SEGMENTS, ik)]

    def _fk_setup(self, matrices, ctrls_grp):
        """FK ctrls hierarchy aligned to the joints. Returns the FK servo angles attrs. """
        parent = ctrls_grp
        for seg, ctrl_info, matrix in zip(SEGMENTS, self.fk_ctrls, matrices):
            ctrl = ctrl_info.pointer
            ctrl.offset_grp.parent_relative(parent)
            ctrl.offset_grp.set_matrix(matrix)
            if self.limits_attr.value:
                self._apply_limit(ctrl, seg)
            parent = ctrl
        return [ctrl.pointer.attr("rotate" + SERVO_AXIS[seg]) for seg, ctrl in zip(SEGMENTS, self.fk_ctrls)]

    def _switch_setup(self, skin, ik_angles, fk_angles, ctrls_grp, switch_matrix):
        """'ik_fk_switch' ctrl (0 = IK, 1 = FK), angles blend, ctrls visibility and servo angles readout.

        Like CA_Arm, the switch ctrl follows the tip joint (so both IK and FK) with a fixed offset.
        """
        switch = self.switch_ctrl.pointer
        switch.offset_grp.parent_relative(ctrls_grp)

        # follow grp stays out of the skeleton (clean export): constrained to the tip joint keeping the offset.
        follow_grp = create_grps(self, ["ik_fk_switch_follow_grp"])[0]
        follow_grp.parent_relative(ctrls_grp)
        follow_grp.set_matrix(switch_matrix)
        follow_grp.parent_constraint_to([str(skin[3])], maintainOffset=True)
        switch.offset_grp.parent_constraint_to([str(follow_grp)], maintainOffset=False)

        switch.add_attr("ik_fk_switch", attributeType="float", min=0, max=1, keyable=True)
        switch_attr = switch.attr("ik_fk_switch")

        for seg, jnt, ik_angle, fk_angle in zip(SEGMENTS, skin, ik_angles, fk_angles):
            blend = mc.createNode("blendTwoAttr", name="{0}_{1}_ik_fk_blend".format(self.name, seg))
            mc.connectAttr(switch_attr, blend + ".attributesBlender")
            mc.connectAttr(ik_angle, blend + ".input[0]")
            mc.connectAttr(fk_angle, blend + ".input[1]")
            mc.connectAttr(blend + ".output", jnt.attr("rotate" + SERVO_AXIS[seg]))

        reverse = mc.createNode("reverse", name="{0}_ik_fk_reverse".format(self.name))
        mc.connectAttr(switch_attr, reverse + ".inputX")
        mc.connectAttr(reverse + ".outputX", self.ik_tip_ctrl.pointer.offset_grp.attr("visibility"))
        mc.connectAttr(switch_attr, self.fk_ctrls[0].pointer.offset_grp.attr("visibility"))

        switch.add_spacer_attr()
        for seg, jnt in zip(SEGMENTS, skin):
            attr = switch.add_attr("{0}_angle".format(seg), attributeType="float")
            mc.setAttr(attr, channelBox=True)
            mc.connectAttr(jnt.attr("rotate" + SERVO_AXIS[seg]), attr)

        return switch_attr

    def _apply_limit(self, node, seg):
        """Limit 'node' servo axis to the 'seg' servo range. """
        axis = SERVO_AXIS[seg]
        low, high = [attr.value for attr in self.limit_attrs[seg]]
        mc.transformLimits(str(node), **{"rotation" + axis: (low, high), "enableRotation" + axis: (1, 1)})
