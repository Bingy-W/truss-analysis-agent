"""
Abaqus Python 脚本：10跨4层复杂桁架验证算例
基于 experiments/highscale2d/cases.py 中的 build_truss_10span_4level() 函数

算例参数：
- 几何：10跨×4层，跨长4m，层高3m
- 节点：规则网格，55个节点
- 杆件：约124根（水平杆50 + 竖向杆44 + 斜杆30）
- 材料：钢材，弹性模量 E=2.06e11 Pa，泊松比 ν=0.3
- 截面：杆件截面积 A=4.0e-3 m²
- 边界：左下角铰支(ux=0, uy=0)，右下角滚支(uy=0)
- 荷载：顶层节点竖向荷载-35kN + 不对称水平荷载(左半5kN，右半8kN)

运行方法：
1. 在 Abaqus CAE 中 File → Run Script 选择此文件
2. 或命令行: abaqus cae noGUI=truss_10span_4level_abaqus.py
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


def _vertex_region(inst, x, y, tol=1e-6):
    verts = inst.vertices.getByBoundingBox(
        xMin=x - tol, xMax=x + tol,
        yMin=y - tol, yMax=y + tol,
        zMin=-tol, zMax=tol,
    )
    if len(verts) == 0:
        raise ValueError('Vertex not found at ({}, {})'.format(x, y))
    return regionToolset.Region(vertices=verts)

def create_truss_model():
    """创建10跨4层桁架模型"""

    # 删除现有模型（避免重复）
    modelName = 'Truss_10span_4level'
    if modelName in mdb.models.keys():
        del mdb.models[modelName]

    # 创建新模型
    myModel = mdb.Model(name=modelName)

    # ==================== 参数定义 ====================
    n_span = 10      # 跨数
    n_level = 4      # 层数
    span_len = 4.0   # 跨长 (m)
    level_h = 3.0    # 层高 (m)

    E = 2.06e11      # 弹性模量 (Pa)
    nu = 0.3         # 泊松比
    A = 4.0e-3       # 截面积 (m²)

    # ==================== 创建部件 ====================
    # 创建二维桁架部件
    mySketch = myModel.ConstrainedSketch(name='TrussSketch', sheetSize=50.0)

    # 生成节点
    nodes = {}
    for lv in range(n_level + 1):
        for i in range(n_span + 1):
            nid = lv * (n_span + 1) + i
            x = i * span_len
            y = lv * level_h
            nodes[nid] = (x, y)

    # 生成杆件（线）
    elements = []
    eid = 0

    # 1. 水平杆件: 5层 × 10跨 = 50
    for lv in range(n_level + 1):
        base = lv * (n_span + 1)
        for i in range(n_span):
            n1 = base + i
            n2 = base + i + 1
            p1 = nodes[n1]
            p2 = nodes[n2]
            mySketch.Line(point1=p1, point2=p2)
            elements.append((eid, n1, n2))
            eid += 1

    # 2. 竖向杆件: 11列 × 4层 = 44
    for lv in range(n_level):
        base1 = lv * (n_span + 1)
        base2 = (lv + 1) * (n_span + 1)
        for i in range(n_span + 1):
            n1 = base1 + i
            n2 = base2 + i
            p1 = nodes[n1]
            p2 = nodes[n2]
            mySketch.Line(point1=p1, point2=p2)
            elements.append((eid, n1, n2))
            eid += 1

    # 3. 斜杆: 上两层每格一根 (10*2=20)
    for lv in [2, 3]:
        b1 = lv * (n_span + 1)
        b2 = (lv + 1) * (n_span + 1)
        for i in range(n_span):
            if (i + lv) % 2 == 0:
                n1, n2 = b1 + i, b2 + i + 1
            else:
                n1, n2 = b1 + i + 1, b2 + i
            p1 = nodes[n1]
            p2 = nodes[n2]
            mySketch.Line(point1=p1, point2=p2)
            elements.append((eid, n1, n2))
            eid += 1

    # 4. 下两层隔跨布置斜杆: 5*2=10
    for lv in [0, 1]:
        b1 = lv * (n_span + 1)
        b2 = (lv + 1) * (n_span + 1)
        for i in range(0, n_span, 2):
            if (i + lv) % 2 == 0:
                n1, n2 = b1 + i, b2 + i + 1
            else:
                n1, n2 = b1 + i + 1, b2 + i
            p1 = nodes[n1]
            p2 = nodes[n2]
            mySketch.Line(point1=p1, point2=p2)
            elements.append((eid, n1, n2))
            eid += 1

    print(f"创建桁架部件: {len(nodes)} 个节点, {len(elements)} 根杆件")

    # 从草图创建部件
    myPart = myModel.Part(name='TrussPart', dimensionality=TWO_D_PLANAR,
                          type=DEFORMABLE_BODY)
    myPart.BaseWire(sketch=mySketch)

    # ==================== 材料定义 ====================
    myMaterial = myModel.Material(name='Steel')
    myMaterial.Elastic(table=((E, nu),))
    # 注: 桁架单元不需要定义密度，但可根据需要添加
    # myMaterial.Density(table=((7850,),))  # 钢密度 kg/m³

    # ==================== 截面定义 ====================
    # 创建桁架截面
    mySection = myModel.TrussSection(name='TrussSection',
                                     material='Steel',
                                     area=A)

    # 将截面分配给所有边
    edges = myPart.edges
    region = regionToolset.Region(edges=edges)
    myPart.SectionAssignment(region=region, sectionName='TrussSection')

    # ==================== 装配 ====================
    myAssembly = myModel.rootAssembly
    myInstance = myAssembly.Instance(name='TrussInstance', part=myPart, dependent=ON)

    # ==================== 分析步 ====================
    myModel.StaticStep(name='Static', previous='Initial',
                       description='Static analysis of truss')

    # ==================== 边界条件 ====================
    # 左下角铰支 (节点0): ux=0, uy=0
    region1 = _vertex_region(myInstance, 0.0, 0.0)
    myModel.DisplacementBC(name='FixedSupport', createStepName='Static',
                           region=region1, u1=0.0, u2=0.0, ur3=UNSET)

    # 右下角滚支 (节点10): uy=0
    region2 = _vertex_region(myInstance, n_span * span_len, 0.0)
    myModel.DisplacementBC(name='RollerSupport', createStepName='Static',
                           region=region2, u1=UNSET, u2=0.0, ur3=UNSET)

    # ==================== 荷载 ====================
    # 顶层节点荷载 (第4层)
    top_base = n_level * (n_span + 1)
    for i in range(1, n_span):  # 排除两端节点
        nid = top_base + i
        x = i * span_len
        y = n_level * level_h

        # 通过几何顶点定位加载点
        region = _vertex_region(myInstance, x, y)

        # 确定水平荷载大小
        fx = 8e3 if i >= n_span // 2 else 5e3  # 左半5kN，右半8kN
        fy = -35e3  # 竖向荷载-35kN

        # 创建集中力
        loadName = f'Load_Node{nid}'
        myModel.ConcentratedForce(name=loadName, createStepName='Static',
                                  region=region, cf1=fx, cf2=fy, distributionType=UNIFORM)

    print(f"施加了 {n_span-1} 个顶层节点荷载")

    # ==================== 网格划分 ====================
    # 选择所有边
    edges = myPart.edges
    myPart.seedEdgeByNumber(edges=edges, number=1)  # 每个杆件1个单元

    # 设置单元类型: 二维桁架单元 T2D2
    elemType = mesh.ElemType(elemCode=T2D2, elemLibrary=STANDARD)
    myPart.setElementType(regions=(edges,), elemTypes=(elemType,))

    # 生成网格
    myPart.generateMesh()

    print("网格划分完成")

    # ==================== 作业提交 ====================
    jobName = 'Truss_10span_4level_Analysis'
    myJob = mdb.Job(name=jobName, model=modelName, description='10-span 4-level truss')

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
    print("3. 或命令行: abaqus cae noGUI=experiments/highscale2d/truss_10span_4level_abaqus.py")
    print(f"结果文件: {jobName}.odb")

    return myModel, myJob

def post_process(jobName='Truss_10span_4level_Analysis'):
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
        maxDisp = max([abs(v.data[0]) for v in displacement.values()] +
                      [abs(v.data[1]) for v in displacement.values()])
        print(f"最大位移: {maxDisp:.6f} m")

        # 读取轴力（桁架单元力）
        if 'SF' in lastFrame.fieldOutputs:  # 杆件力
            sf = lastFrame.fieldOutputs['SF']
            print("\n===== 杆件轴力 (前10个单元) =====")
            for i, value in enumerate(sf.values()):
                if i >= 10:
                    break
                print(f"单元 {value.elementLabel}: 轴力 = {value.data[0]:.1f} N")

        # 读取反力
        rf = lastFrame.fieldOutputs['RF']
        print("\n===== 支座反力 =====")
        for value in rf.values():
            node = value.nodeLabel
            rx, ry = value.data[0], value.data[1]
            if abs(rx) > 1e-3 or abs(ry) > 1e-3:
                print(f"节点 {node}: Rx={rx:.1f} N, Ry={ry:.1f} N")

        odb.close()

    except Exception as e:
        print(f"后处理错误: {e}")
        print("请确保作业已成功运行并生成 .odb 文件")

if __name__ == '__main__':
    print("=" * 60)
    print("10跨4层复杂桁架 Abaqus 验证脚本")
    print("=" * 60)

    # 创建模型并提交作业
    model, job = create_truss_model()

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