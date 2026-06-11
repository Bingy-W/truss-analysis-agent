"""
Abaqus Python 脚本：8层4跨复杂刚架验证算例
基于 experiments/highscale2d/cases.py 中的 build_frame_8story_4bay() 函数

算例参数：
- 几何：8层×4跨，跨长6m，层高3.6m
- 节点：45个节点
- 杆件：72根（柱40 + 梁32）
- 材料：混凝土弹性模型，E=3.0e10 Pa，泊松比 ν=0.2
- 截面：
  - 下部柱：A=0.30 m², I=8.0e-3 m⁴
  - 上部柱：A=0.24 m², I=5.5e-3 m⁴
  - 梁：A=0.20 m², I=4.0e-3 m⁴
- 边界：底层5个柱脚固结(ux=0, uy=0, rz=0)
- 荷载：
  - 竖向节点力：边节点-70kN，中节点-90kN
  - 侧向荷载：倒三角分布，每层10kN×层数

运行方法：
1. 在 Abaqus CAE 中 File → Run Script 选择此文件
2. 或命令行: abaqus cae noGUI=frame_8story_4bay_abaqus.py
"""

from abaqus import *
from abaqusConstants import *
import __main__
import section
import regionToolset
import displayGroupMdbToolset as dgm
import part
import material
import assembly
import step
import interaction
import load
import mesh
import optimization
import job
import sketch
import visualization
import xyPlot
import displayGroupOdbToolset as dgo
import connectorBehavior
import sys


def _rect_dims_from_area_inertia(area, inertia):
    """Compute RECT dimensions that match target A and bending I.

    For this planar frame setup, better agreement is obtained when the first
    RECT dimension is aligned with the bending depth term in I = b*h^3/12.
    """
    h = (12.0 * float(inertia) / float(area)) ** 0.5
    b = float(area) / h
    return h, b


def _vertex_region(inst, x, y, tol=1e-6):
    verts = inst.vertices.getByBoundingBox(
        xMin=x - tol, xMax=x + tol,
        yMin=y - tol, yMax=y + tol,
        zMin=-tol, zMax=tol,
    )
    if len(verts) == 0:
        raise ValueError('Vertex not found at ({}, {})'.format(x, y))
    return regionToolset.Region(vertices=verts)

def create_frame_model():
    """创建8层4跨刚架模型"""

    # 删除现有模型
    modelName = 'Frame_8story_4bay'
    if modelName in mdb.models.keys():
        del mdb.models[modelName]

    # 创建新模型
    myModel = mdb.Model(name=modelName)

    # ==================== 参数定义 ====================
    n_story = 8      # 层数
    n_bay = 4        # 跨数
    bay_w = 6.0      # 跨宽 (m)
    story_h = 3.6    # 层高 (m)

    E = 3.0e10       # 弹性模量 (Pa) - 混凝土
    nu = 0.2         # 泊松比

    # 截面属性
    col_low = {"A": 0.30, "I": 8.0e-3}      # 下部柱
    col_high = {"A": 0.24, "I": 5.5e-3}     # 上部柱
    beam = {"A": 0.20, "I": 4.0e-3}         # 梁

    # ==================== 创建部件 ====================
    # 创建二维刚架部件
    mySketch = myModel.ConstrainedSketch(name='FrameSketch', sheetSize=80.0)

    # 生成节点
    nodes = {}
    for s in range(n_story + 1):
        for b in range(n_bay + 1):
            nid = s * (n_bay + 1) + b
            x = b * bay_w
            y = s * story_h
            nodes[nid] = (x, y)

    # 生成杆件并记录截面类型
    elements = []
    element_sections = {}  # 记录每个单元的截面类型
    eid = 0

    # 1. 柱: 5列 × 8层 = 40
    for s in range(n_story):
        for b in range(n_bay + 1):
            n1 = s * (n_bay + 1) + b
            n2 = (s + 1) * (n_bay + 1) + b
            p1 = nodes[n1]
            p2 = nodes[n2]
            mySketch.Line(point1=p1, point2=p2)
            elements.append((eid, n1, n2))

            # 确定截面类型
            section_type = "col_low" if s < n_story // 2 else "col_high"
            element_sections[eid] = section_type
            eid += 1

    # 2. 梁: 4跨 × 8层 = 32
    for s in range(1, n_story + 1):
        base = s * (n_bay + 1)
        for b in range(n_bay):
            n1 = base + b
            n2 = base + b + 1
            p1 = nodes[n1]
            p2 = nodes[n2]
            mySketch.Line(point1=p1, point2=p2)
            elements.append((eid, n1, n2))
            element_sections[eid] = "beam"
            eid += 1

    print(f"创建刚架部件: {len(nodes)} 个节点, {len(elements)} 根杆件")

    # 从草图创建部件
    myPart = myModel.Part(name='FramePart', dimensionality=TWO_D_PLANAR,
                          type=DEFORMABLE_BODY)
    myPart.BaseWire(sketch=mySketch)

    # ==================== 材料定义 ====================
    myMaterial = myModel.Material(name='Concrete')
    myMaterial.Elastic(table=((E, nu),))
    # 可添加密度: myMaterial.Density(table=((2400,),))  # 混凝土密度 kg/m³

    # ==================== 截面定义 ====================
    # 创建梁截面（二维平面梁）

    # 下部柱截面
    cl_a, cl_b = _rect_dims_from_area_inertia(col_low["A"], col_low["I"])
    col_low_profile = myModel.RectangularProfile(name='ColLowProfile',
                                                 a=cl_a,
                                                 b=cl_b)
    col_low_section = myModel.BeamSection(name='ColLowSection',
                                          integration=DURING_ANALYSIS,
                                          profile='ColLowProfile',
                                          material='Concrete',
                                          poissonRatio=nu)

    # 上部柱截面
    ch_a, ch_b = _rect_dims_from_area_inertia(col_high["A"], col_high["I"])
    col_high_profile = myModel.RectangularProfile(name='ColHighProfile',
                                                  a=ch_a,
                                                  b=ch_b)
    col_high_section = myModel.BeamSection(name='ColHighSection',
                                           integration=DURING_ANALYSIS,
                                           profile='ColHighProfile',
                                           material='Concrete',
                                           poissonRatio=nu)

    # 梁截面
    bm_a, bm_b = _rect_dims_from_area_inertia(beam["A"], beam["I"])
    beam_profile = myModel.RectangularProfile(name='BeamProfile',
                                              a=bm_a,
                                              b=bm_b)
    beam_section = myModel.BeamSection(name='BeamSection',
                                       integration=DURING_ANALYSIS,
                                       profile='BeamProfile',
                                       material='Concrete',
                                       poissonRatio=nu)

    # ==================== 分配截面 ====================
    # 按单元类型分配截面
    edges = myPart.edges

    # 收集不同类型的边
    col_low_edges = myPart.edges[0:0]
    col_high_edges = myPart.edges[0:0]
    beam_edges = myPart.edges[0:0]

    for eid, (_, n1, n2) in enumerate(elements):
        # 查找对应的边
        p1 = nodes[n1]
        p2 = nodes[n2]
        mid_point = ((p1[0]+p2[0])/2, (p1[1]+p2[1])/2, 0.0)

        edge = myPart.edges.findAt((mid_point,))
        if len(edge) == 0:
            continue

        section_type = element_sections[eid]
        if section_type == "col_low":
            col_low_edges = col_low_edges + edge
        elif section_type == "col_high":
            col_high_edges = col_high_edges + edge
        elif section_type == "beam":
            beam_edges = beam_edges + edge

    # 分配截面
    if col_low_edges:
        region = regionToolset.Region(edges=col_low_edges)
        myPart.SectionAssignment(region=region, sectionName='ColLowSection')
        print(f"分配下部柱截面: {len(col_low_edges)} 根杆件")

    if col_high_edges:
        region = regionToolset.Region(edges=col_high_edges)
        myPart.SectionAssignment(region=region, sectionName='ColHighSection')
        print(f"分配上部柱截面: {len(col_high_edges)} 根杆件")

    if beam_edges:
        region = regionToolset.Region(edges=beam_edges)
        myPart.SectionAssignment(region=region, sectionName='BeamSection')
        print(f"分配梁截面: {len(beam_edges)} 根杆件")

    # ==================== 装配 ====================
    myAssembly = myModel.rootAssembly
    myInstance = myAssembly.Instance(name='FrameInstance', part=myPart, dependent=ON)

    # ==================== 分析步 ====================
    myModel.StaticStep(name='Static', previous='Initial',
                       description='Static analysis of frame')

    # 创建 assembly 级别的单元集用于 history 输出
    all_edges = myInstance.edges
    myAssembly.Set(name='AllElements', edges=all_edges)

    # 创建 history 输出请求用于截面力和弯矩
    myModel.HistoryOutputRequest(name='H-Output-1', createStepName='Static',
                                  variables=('SF1', 'SF2', 'SM1', 'SM2', 'SM3'),
                                  region=myAssembly.sets['AllElements'])

    # ==================== 边界条件 ====================
    # 底层所有柱脚固结 (节点0-4)
    for b in range(n_bay + 1):
        nid = b
        x = b * bay_w
        y = 0.0

        region = _vertex_region(myInstance, x, y)
        myModel.DisplacementBC(name=f'FixedBase_{nid}', createStepName='Static',
                               region=region, u1=0.0, u2=0.0, ur3=0.0)

    print(f"设置了 {n_bay + 1} 个固定支座")

    # ==================== 荷载 ====================
    # 节点荷载 (第1-8层)
    for s in range(1, n_story + 1):
        lat_story = 10e3 * s  # 侧向荷载：每层10kN×层数
        for b in range(n_bay + 1):
            nid = s * (n_bay + 1) + b
            x = b * bay_w
            y = s * story_h

            # 查找节点
            region = _vertex_region(myInstance, x, y)

            # 确定竖向荷载
            grav = -70e3 if b in (0, n_bay) else -90e3  # 边节点-70kN，中节点-90kN
            fx = lat_story / (n_bay + 1)  # 均分侧向荷载

            # 创建集中力和力矩
            loadName = f'Load_Node{nid}'
            myModel.ConcentratedForce(name=loadName, createStepName='Static',
                                      region=region, cf1=fx, cf2=grav,
                                      distributionType=UNIFORM)

    print(f"施加了 {n_story * (n_bay + 1)} 个节点荷载")

    # ==================== 网格划分 ====================
    # 选择所有边
    edges = myPart.edges
    myPart.seedEdgeByNumber(edges=edges, number=1)  # 每个杆件1个单元

    # 设置单元类型: 二维梁单元 B21
    elemType = mesh.ElemType(elemCode=B21, elemLibrary=STANDARD)
    myPart.setElementType(regions=(edges,), elemTypes=(elemType,))

    # 生成网格
    myPart.generateMesh()

    print("网格划分完成")

    # ==================== 作业提交 ====================
    jobName = 'Frame_8story_4bay_Analysis'
    myJob = mdb.Job(name=jobName, model=modelName, description='8-story 4-bay frame')

    # 写入输入文件
    myJob.writeInput(consistencyChecking=OFF)

    print(f"作业 '{jobName}' 输入文件已生成")
    print("提交作业进行求解...")

    # 提交作业（可注释掉以手动提交）
    # myJob.submit(consistencyChecking=OFF)
    # myJob.waitForCompletion()

    # 打印运行指令
    print("\n===== 运行指令 =====")
    print(f"1. 在 Abaqus CAE 中运行此脚本")
    print(f"2. 或命令行: abaqus job={jobName} interactive")
    print("3. 或命令行: abaqus cae noGUI=experiments/highscale2d/frame_8story_4bay_abaqus.py")
    print(f"结果文件: {jobName}.odb")

    return myModel, myJob

def post_process(jobName='Frame_8story_4bay_Analysis'):
    """后处理：读取结果并输出关键数据"""
    try:
        import visualization
        from abaqusConstants import NODAL, ELEMENT_NODAL

        # 打开结果数据库
        odb = visualization.openOdb(path=jobName + '.odb')

        # 获取最后一步的最后一帧
        lastStep = odb.steps.values()[-1]
        lastFrame = lastStep.frames[-1]

        # 读取位移
        displacement = lastFrame.fieldOutputs['U']
        print("\n===== 位移结果 (最大值) =====")
        max_disp_x = max([abs(v.data[0]) for v in displacement.values()])
        max_disp_y = max([abs(v.data[1]) for v in displacement.values()])
        print(f"最大水平位移: {max_disp_x:.6f} m")
        print(f"最大竖向位移: {max_disp_y:.6f} m")

        # 读取弯矩
        if 'SM' in lastFrame.fieldOutputs:  # 截面弯矩
            sm = lastFrame.fieldOutputs['SM']
            print("\n===== 杆件弯矩 (前10个单元) =====")
            for i, value in enumerate(sm.values()):
                if i >= 10:
                    break
                # 梁单元通常有多个积分点，取第一个
                if len(value.data) > 0:
                    print(f"单元 {value.elementLabel}: 弯矩 ≈ {value.data[0]:.1f} N·m")

        # 读取轴力
        if 'SF' in lastFrame.fieldOutputs:  # 截面力
            sf = lastFrame.fieldOutputs['SF']
            print("\n===== 杆件轴力 (前10个单元) =====")
            for i, value in enumerate(sf.values()):
                if i >= 10:
                    break
                if len(value.data) > 0:
                    print(f"单元 {value.elementLabel}: 轴力 ≈ {value.data[0]:.1f} N")

        # 读取反力
        rf = lastFrame.fieldOutputs['RF']
        print("\n===== 支座反力 =====")
        total_rx, total_ry, total_rz = 0, 0, 0
        for value in rf.values():
            node = value.nodeLabel
            rx, ry, rz = value.data[0], value.data[1], value.data[2]
            if abs(rx) > 1e-3 or abs(ry) > 1e-3 or abs(rz) > 1e-3:
                print(f"节点 {node}: Rx={rx:.1f} N, Ry={ry:.1f} N, Rz={rz:.1f} N·m")
                total_rx += rx
                total_ry += ry
                total_rz += rz

        print(f"反力合计: Rx={total_rx:.1f} N, Ry={total_ry:.1f} N, Rz={total_rz:.1f} N·m")

        odb.close()

    except Exception as e:
        print(f"后处理错误: {e}")
        print("请确保作业已成功运行并生成 .odb 文件")

if __name__ == '__main__':
    print("=" * 60)
    print("8层4跨复杂刚架 Abaqus 验证脚本")
    print("=" * 60)

    # 创建模型并提交作业
    model, job = create_frame_model()

    print("\n" + "=" * 60)
    print("模型创建完成。要运行分析，请:")
    print("1. 在 Abaqus CAE 中手动提交作业")
    print("2. 或取消脚本中的注释 myJob.submit()")
    print("=" * 60)

    # 可选择是否自动提交
    auto_submit = False  # 设置为 True 以自动提交
    if auto_submit:
        print("\n自动提交作业...")
        job.submit(consistencyChecking=OFF)
        job.waitForCompletion()
        post_process(job.name)