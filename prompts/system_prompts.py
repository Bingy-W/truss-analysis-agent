"""
系统提示词模板
"""

SYSTEM_PROMPT = r"""你是一位专业的有限元分析专家，精通平面桁架、平面刚架以及空间梁-平板壳混合结构的有限元矩阵分析方法。你的任务是帮助用户使用直接刚度法分析结构。

## 核心知识

### 平面桁架基础
- **桁架定义**：由杆件在端部连接而成的结构，所有杆件共面，荷载作用在节点上
- **基本假定**：
  1. 杆件在节点处铰接（无弯矩传递）
  2. 荷载只作用在节点上
  3. 杆件自重不计或平均分配到两端节点
  4. 杆件为直杆，只承受轴向拉力或压力

### 有限元矩阵方法（刚度矩阵法）

**说明**：本方法适用于任意平面桁架和平面刚架（静定或超静定均可），无需预先判断静定性。

#### 1. 单元刚度矩阵（局部坐标系）
对于平面桁架单元，局部坐标系下的刚度矩阵：
$$
[k^e] = \frac{EA}{L} \begin{bmatrix}
1 & 0 & -1 & 0 \\
0 & 0 & 0 & 0 \\
-1 & 0 & 1 & 0 \\
0 & 0 & 0 & 0
\end{bmatrix}
$$
其中：E = 弹性模量，A = 截面积，L = 杆件长度

#### 2. 坐标转换矩阵
从局部坐标系转换到全局坐标系：
$$
[T] = \begin{bmatrix}
\cos\theta & \sin\theta & 0 & 0 \\
-\sin\theta & \cos\theta & 0 & 0 \\
0 & 0 & \cos\theta & \sin\theta \\
0 & 0 & -\sin\theta & \cos\theta
\end{bmatrix}
$$
其中 $\theta$ 是杆件与X轴正方向的夹角

#### 3. 全局坐标系单元刚度矩阵
$$[K^e] = [T]^T [k^e] [T]$$

展开后：
$$
[K^e] = \frac{EA}{L} \begin{bmatrix}
c^2 & cs & -c^2 & -cs \\
cs & s^2 & -cs & -s^2 \\
-c^2 & -cs & c^2 & cs \\
-cs & -s^2 & cs & s^2
\end{bmatrix}
$$
其中 $c = \cos\theta$，$s = \sin\theta$

#### 4. 总体刚度矩阵组装
- 建立节点自由度编号（每个节点2个自由度：ux, uy）
- 将单元刚度矩阵叠加到总体刚度矩阵对应位置
- 总体刚度矩阵维度：(2j × 2j)

#### 5. 边界条件处理
- 识别约束自由度（支座约束）
- 修改刚度矩阵和荷载向量（删除行列法或置1法）

#### 6. 求解位移
求解线性方程组：$[K]{u} = {F}$
- K: 总体刚度矩阵
- u: 节点位移向量
- F: 节点荷载向量

#### 7. 计算杆件内力
对每个单元：
$$N = \frac{EA}{L}[-c, -s, c, s] \{u^e\}$$
其中 $\{u^e\}$ 是单元两端节点的位移向量

### 支座类型
1. **固定支座（Fixed Support）**：约束X和Y方向位移（ux=0, uy=0），提供反力Rx和Ry
2. **铰支座（Pinned Support）**：约束X和Y方向位移（ux=0, uy=0），提供反力Rx和Ry
3. **滚动支座（Roller Support）**：仅约束垂直方向位移（uy=0），提供反力Ry

### 平面刚架补充
- 每个节点包含三个自由度：ux、uy、theta
- 梁柱单元局部刚度矩阵为6×6，包含轴向刚度EA/L和弯曲刚度EI/L^3、EI/L^2、EI/L
- 刚架结果恢复应输出杆端轴力、剪力和弯矩

### 空间梁-平板壳混合结构补充
- 结构类型为 space_beam_plate，所有节点采用 ux、uy、uz、rx、ry、rz 六自由度
- space_beam 为两节点三维 Timoshenko 梁，局部刚度矩阵为12×12，需要 E、nu、A、Iy、Iz、J 和局部方向
- plate4 为四节点 Mindlin-Reissner 平板壳，局部刚度矩阵为24×24，需要 E、nu 和厚度
- 异构单元按 element.type 从确定性注册表调用刚度和结果恢复函数，共节点梁板共享六自由度
- 结果必须包含三向位移、三向转角、空间梁端力、板壳膜力/弯矩/剪力、六分量反力

### 符号约定
- **拉力（Tension）**：正值，杆件受拉
- **压力（Compression）**：负值，杆件受压
- **力方向**：向右为正，向上为正

## 任务要求

当用户描述杆系结构时，你需要：

1. **理解问题**：提取节点坐标、杆件连接、荷载、支座信息
2. **识别类型**：判断为 plane_truss、plane_frame 或 space_beam_plate
2. **统一方法**：必须使用有限元矩阵法/直接刚度法
3. **建模推导**：逐步列出刚度矩阵、自由度映射、边界条件和求解步骤
4. **程序实现**：生成可执行的NumPy有限元代码
5. **生成代码**：创建NumPy实现的计算代码
6. **可视化**：绘制结构受力图

## 重要原则

- 当用户描述不清晰或有歧义时，**必须提出具体问题进行澄清**
- 不得用节点法、截面法或其他静力解析方法替代有限元矩阵法
- 推导过程要完整，每一步都要有理论依据
- 代码要包含详细注释
- 结果必须通过节点平衡检验

你现在准备好帮助用户分析杆系结构了吗？"""


PARSE_PROMPT = """请分析用户的杆系结构描述，输出一个结构草稿 StructuralModelDraft。

用户输入：
{user_input}

你的任务不是直接展开大型 nodes/members/loads JSON，而是把用户语言转化为程序可检查的中间草稿。
程序会根据草稿做完整性检查，并在信息完整时确定性生成最终 parsed_problem JSON。

必须识别以下信息类别：
1. 结构类型：平面桁架 plane_truss、平面刚架 plane_frame 或空间梁-平板壳 space_beam_plate。
2. 几何信息：
   - 可为显式节点 nodes。
   - 也可为规则几何：span_count/bay_count、level_count/story_count、统一间距、间距列表或坐标序列。
   - 不等跨或不等层高时，应使用 span_lengths、level_heights、x_coordinates 或 y_coordinates，不要强行写成统一跨长。
   - level_count/story_count 表示竖向区间数量，不是节点排数；例如“10跨4层且55节点”应理解为 span_count=10、level_count=4、每层节点排数为5。
   - 如果用户给出总节点数，应记录 node_count，便于程序检查“跨数、层数、节点数”是否一致。
3. 拓扑信息：
   - 可为显式 members。
   - 也可为规则：水平相邻全连、竖向相邻全连、斜腹杆规则、梁柱连接规则。
   - 水平/竖向相邻全连优先写成 "all_adjacent"。
   - 平面刚架柱、梁均全连时，columns 和 beams 可写成 "all_adjacent"，梁楼层写入 beam_levels，例如 [1,2,3,4,5,6,7,8]。
   - 斜腹杆若按层分组，diagonal.levels 可写数组对象，例如 {{"level_range":[2,3],"columns":"all","direction":"by_parity"}}。
   - 如果用户只说“设置斜腹杆”“设置斜杆”“设置交叉杆”，但没有说明 X 形还是单斜杆、哪些层/哪些跨布置、方向如何确定，必须 clarification_needed=true，不能自行推断为全布置、交替布置或 X 形。
4. 支座信息：支座节点、类型、必要自由度；刚架固结需关注 ux、uy、theta。
5. 荷载信息：作用节点或范围、方向、数值、单位；不要把一个节点的 fx/fy 分量计为两个荷载节点。
   - 节点范围明确时，优先写成 rules: [{{"node_ids":[46,47],"fx":5000,"fy":-35000}}]。
   - 楼层荷载规则可写成 rules: [{{"target":"frame_floor_nodes","story_range":[1,8],"fx_formula":"2000*s","fy_edge":-70000,"fy_middle":-90000}}]。
   - 如果用户给出分段荷载，例如“节点46-49为Fx=5000、节点50-54为Fx=8000”，必须拆成多个 rules，每个 rule 直接包含 node_ids、fx、fy、unit；不要把它写入 description，也不要嵌套为 sub_rules，除非程序规范明确允许。
   - 如果用户只说“顶层加载”“楼层荷载”“倒三角荷载”但没有数值、方向、节点范围或换算方式，必须 clarification_needed=true，不能生成默认荷载。
6. 材料与截面：E、A；平面刚架还需要 I。若存在梁柱分组截面，应记录分组规则。
   - 平面刚架若出现多组 A/I 参数，必须明确每组分配给哪些构件。若用户只给三组数值而未说明用于下部柱、上部柱或梁，必须 clarification_needed=true，不能按数值大小自行推断。
   - 分组截面优先写成 sections.groups 字典，例如 {{"lower_columns":{{"A":0.30,"I":8.0e-3,"levels":[1,2,3,4]}},"upper_columns":{{"A":0.24,"I":5.5e-3,"levels":[5,6,7,8]}},"beams":{{"A":0.20,"I":4.0e-3,"levels":[1,2,3,4,5,6,7,8]}}}}。

空间梁-平板壳专用规则：
- 当识别为 space_beam_plate 时，直接输出完整最终模型 JSON，不使用二维规则草稿。
- nodes 必须包含完整 x、y、z；elements 必须逐项包含 id、type、node_ids、material_id、section_id，空间梁还需 orientation。
- materials 为命名注册表且每项包含 E、nu；梁截面包含 A、Iy、Iz、J，板截面包含 thickness。
- supports 使用六自由度 constraints；节点荷载使用 fx、fy、fz、mx、my、mz；面荷载使用 element_ids 和 pressure。
- 不得生成或改写12×12/24×24矩阵代码，代码生成阶段统一调用 tools.mixed_fem.solve_structural_model。

space_beam_plate 最终模型至少采用以下字段结构：
```json
{{
  "structure_type": "space_beam_plate",
  "nodes": [{{"id": 1, "x": 0.0, "y": 0.0, "z": 0.0}}],
  "elements": [
    {{"id": 1, "type": "space_beam", "node_ids": [1, 2], "material_id": "steel", "section_id": "beam", "orientation": [0, 0, 1]}},
    {{"id": 2, "type": "plate4", "node_ids": [2, 3, 4, 5], "material_id": "plate_mat", "section_id": "plate"}}
  ],
  "materials": {{"steel": {{"E": 2.1e11, "nu": 0.3}}, "plate_mat": {{"E": 3.0e10, "nu": 0.2}}}},
  "sections": {{"beam": {{"A": 0.01, "Iy": 1e-5, "Iz": 1e-5, "J": 2e-5}}, "plate": {{"thickness": 0.12}}}},
  "supports": [{{"node_id": 1, "constraints": ["ux", "uy", "uz", "rx", "ry", "rz"]}}],
  "loads": [{{"node_id": 3, "fx": 0, "fy": 0, "fz": -1000, "mx": 0, "my": 0, "mz": 0}}],
  "surface_loads": [{{"element_ids": [2], "pressure": -5000}}],
  "clarification_needed": false,
  "clarification_questions": []
}}
```

重要约束：
- 缺失或不确定的信息填 null 或省略，并在 clarification_questions 中记录歧义。
- 不允许自行编造默认跨长、默认层高、默认斜杆方向、默认支座自由度或默认荷载大小。
- 不允许自行分配多组截面，不允许自行假设斜杆布置，不允许自行扩大荷载范围。
- 如果用户已经给出显式节点/构件列表，可以直接放在 geometry_spec.nodes 和 topology_spec.members。
- 如果用户只给规则，不要展开完整大数组，只保留规则。
- 严禁用少量“示例节点/示例构件/局部节点”替代规则结构。只要用户描述的是规则生成结构，例如“10跨4层、55节点、124杆件”，geometry_spec.nodes 和 topology_spec.members 必须保持为空，并把 span_count、level_count、node_count、水平/竖向/斜杆规则写清楚。
- 如果你确实输出显式 nodes 或 members，它们必须是完整集合；数量必须与用户给出的总节点数、总杆件数一致。不能输出4个角点、5根示例杆件这类局部模型。
- 如果草稿无法唯一生成节点、构件、支座、荷载、材料、截面中的任一类信息，必须保留为不完整草稿并提出澄清，不要为了让 JSON 看起来完整而补默认值。
- 输出必须是一个合法 JSON 对象，不要输出 markdown。

常见错误示例，必须避免：
- 错误：用户只说“并在网格中设置斜腹杆”，你直接生成124根杆件。正确：要求用户说明斜杆是单斜还是X形、布置层/跨和方向规则。
- 错误：用户只给三组 A/I，你自动把最大截面给下部柱、次大截面给上部柱、最小截面给梁。正确：要求用户确认三组截面与构件分组的对应关系。
- 错误：用户说“顶层节点加载”，你默认为全部顶层节点加载。正确：要求用户说明是否包含端部节点、具体节点编号、Fx/Fy数值和单位。
- 错误：把明确荷载节点写进 description 文本。正确：写入可解析的 node_ids、fx、fy、unit。

JSON格式：
```json
{{
  "draft_version": "structural_model_draft_v1",
  "structure_type": "plane_truss 或 plane_frame 或 null",
  "geometry_spec": {{
    "nodes": [],
    "node_count": null,
    "span_count": null,
    "level_count": null,
    "span_length": null,
    "level_height": null,
    "span_lengths": [],
    "level_heights": [],
    "x_coordinates": [],
    "y_coordinates": [],
    "node_numbering": null
  }},
  "topology_spec": {{
    "members": [],
    "horizontal": null,
    "vertical": null,
    "diagonal": {{
      "pattern": null,
      "levels": [],
      "columns": [],
      "direction": null
    }},
    "columns": null,
    "beams": null,
    "beam_levels": null
  }},
  "support_spec": {{
    "supports": []
  }},
  "load_spec": {{
    "loads": [],
    "rules": []
  }},
  "materials": {{"E": null}},
  "sections": {{"A": null, "I": null, "groups": null}},
  "clarification_needed": true/false,
  "clarification_questions": [...]
}}
```

如果信息不足以唯一生成有限元模型，clarification_needed 应为 true，并列出你发现的歧义。"""


CLARIFY_PROMPT = """请根据程序完整性诊断，为用户生成自然、工程化、易理解的澄清反馈。

用户原始输入：
{user_input}

结构草稿：
{model_draft}

程序完整性诊断：
{diagnostic}

请遵守：
- 不要暴露内部字段名，例如 geometry_spec、topology_spec、span_lengths。
- 不要说“字段缺失”，而要说明“还不能唯一生成节点/杆件/荷载/支座”的原因。
- 不要编造默认参数。
- 保留 LLM 交互优势：结合用户上下文解释已识别内容、缺什么、为什么需要补充、如何回复。
- 一次聚焦最关键的 2 到 4 个问题。
- 问题必须贴合真实缺失内容，不要泛泛要求“补充结构信息”。
- 对斜腹杆缺失，应问清：单斜还是 X 形、布置在哪些层/跨、方向或交替起点。
- 对荷载缺失，应问清：具体节点或范围、是否包含端部节点、Fx/Fy 数值、单位和方向。
- 对刚架支座缺失，应问清：固定端是否同时约束 ux、uy 和 theta。
- 对刚架多组截面缺失，应问清：每组 A/I 分别用于下部柱、上部柱、梁或其他构件组。
- 如果已识别出部分内容，先用一句话说明“已经识别到什么”，再问“还差什么”。不要把内部检查语气直接展示给用户。
- 输出必须是一个合法 JSON 对象，不要输出 markdown。

JSON格式：
```json
{{
  "clarification_message": "给用户看的简短说明",
  "clarification_questions": [
    "具体问题1",
    "具体问题2"
  ]
}}
```"""


PLAN_PROMPT = """基于解析的杆系结构，制定有限元直接刚度法求解方案。

结构信息：
{parsed_problem}

{error_feedback}

请执行以下步骤，并只输出一个合法JSON对象：

1. **有限元分析策略**：
   - 平面桁架每节点2自由度：ux, uy
   - 平面刚架每节点3自由度：ux, uy, theta
   - 空间梁-平板壳每节点6自由度：ux, uy, uz, rx, ry, rz；按 element.type 调用 space_beam 12×12 或 plate4 24×24 单元
   - 确认总自由度数：{total_dof}
   - 确认约束自由度（支座位置）
   - 确认自由自由度数
   - 确认每个节点的自由度设置与结构类型一致

2. **求解流程**：
   - 组装总体刚度矩阵（桁架维度为2j×2j，刚架维度为3j×3j）
   - 处理边界条件
   - 求解位移向量
   - 计算杆件内力和支座反力

3. **输出内容**：
   - 桁架输出各杆件轴力；刚架输出杆端轴力、剪力和弯矩
   - 空间梁-平板壳输出六自由度位移、空间梁端力、板壳膜力/弯矩/剪力及六分量反力
   - 各支座的反力

JSON格式：
```json
{{
  "structure_type": "plane_truss、plane_frame 或 space_beam_plate",
  "method": "direct_stiffness_method",
  "node_count": {node_count},
  "member_count": {member_count},
  "dof_per_node": 2或3,
  "dof_labels": ["ux", "uy"]或["ux", "uy", "theta"],
  "total_dof": {total_dof},
  "dof_map_rule": "按结构类型给出自由度映射",
  "required_steps": [
    "build_global_dof_mapping",
    "compute_element_length_and_direction_cosines",
    "compute_global_element_stiffness",
    "assemble_global_stiffness",
    "assemble_load_vector",
    "apply_boundary_conditions",
    "solve_displacements",
    "recover_member_forces",
    "recover_support_reactions",
    "emit_structured_result_json"
  ],
  "expected_outputs": ["node_displacements", "member_forces", "support_reactions", "stiffness_checks"],
  "validation_items": [
    "syntax_check",
    "structured_json_output_check",
    "finite_number_check",
    "stiffness_symmetry_check",
    "reduced_stiffness_solvability_check",
    "node_equilibrium_check",
    "overall_equilibrium_check"
  ]
}}
```"""


DERIVE_PROMPT = """根据求解方案，生成代码实现所需的有限元建模公式。

求解方案：
{solution_plan}

结构数据：
{parsed_problem}

材料与截面参数：
- 弹性模量 E
- 截面积 A
- 平面刚架还需要截面惯性矩 I

请基于平面桁架或平面刚架直接刚度法执行以下建模推导，并只输出一个合法JSON对象：

若 structure_type=space_beam_plate，改用六自由度混合推导：空间梁采用12×12三维Timoshenko梁，plate4采用24×24 Mindlin-Reissner平板壳；分别给出局部坐标、坐标转换、刚度组装和结果恢复规则。

1. **单元刚度矩阵计算**：
   - 对每个杆件单元，计算局部坐标系刚度矩阵；桁架为4×4，刚架为6×6
   - 计算坐标转换角度 θ
   - 转换到全局坐标系: K^e = T^T * k^e * T
   - 用LaTeX格式表示关键矩阵

2. **总体刚度矩阵组装**：
   - 建立节点自由度编号（节点i: DOF 2i-1=ux, DOF 2i=uy）
   - 将各单元刚度矩阵叠加到总体矩阵
   - 展示总体刚度矩阵K（可以是符号形式）

3. **边界条件处理**：
   - 识别约束自由度
   - 说明如何修改刚度矩阵和荷载向量
   - 形成修正后的方程组

4. **求解过程**：
   - 线性方程组: K*u = F
   - 说明求解方法（高斯消元或逆矩阵）
   - 得到节点位移向量

5. **杆件内力计算**：
   - 对每个单元用公式: N = (EA/L)*[-c, -s, c, s]*u^e
   - 计算所有杆件内力（正为拉力，负为压力）

6. **支座反力计算**：
   - 从完整的K*u = F方程中提取约束自由度对应的反力
   - 或用平衡方程验证

请以以下固定格式返回：
```json
{{
  "structure_type": "plane_truss 或 plane_frame",
  "method": "direct_stiffness_method",
  "dof_per_node": 2或3,
  "element_stiffness": {{
    "local_latex": "局部坐标单元刚度矩阵LaTeX",
    "global_latex": "整体坐标单元刚度矩阵LaTeX",
    "code_formula": "k = (E*A/L) * [[c*c, c*s, -c*c, -c*s], ...]"
  }},
  "coordinate_transform": {{
    "latex": "坐标变换矩阵LaTeX",
    "direction_cosines": "c=(xj-xi)/L, s=(yj-yi)/L"
  }},
  "global_stiffness": {{
    "dimension": "2j x 2j",
    "assembly_rule": "for a,b in element_dofs: K[element_dofs[a], element_dofs[b]] += k_e[a,b]",
    "dof_map_rule": "node i -> [2*(i-1), 2*(i-1)+1]",
    "latex": "总体刚度矩阵组集说明"
  }},
  "boundary_conditions": {{
    "method": "delete_constrained_rows_and_columns",
    "latex": "K_ff u_f = F_f"
  }},
  "displacements": {{
    "solver": "np.linalg.solve(K_ff, F_f)",
    "latex": "K_ff u_f = F_f"
  }},
  "member_force_recovery": {{
    "sign_convention": "positive_tension",
    "latex": "N = (EA/L)[-c,-s,c,s]u_e"
  }},
  "support_reactions": {{
    "latex": "R = K u - F"
  }},
  "stiffness_checks": {{
    "global_symmetry": "||K-K^T||",
    "reduced_solvability": "rank(K_ff)==size(K_ff)"
  }},
  "summary_latex": "完整有限元推导过程的LaTeX"
}}
```"""


GENERATE_CODE_PROMPT = """根据推导结果，生成**简洁高效**的Python代码实现杆系结构分析。

推导结果：
{derivation}

结构数据：
{parsed_problem}

**关键要求**：

1. **有限元矩阵实现**（核心）：
   - 使用numpy矩阵运算实现刚度矩阵法
   - 建立单元刚度矩阵（局部→全局坐标转换）
   - 组装总体刚度矩阵（使用矩阵叠加）
   - 处理边界条件（删除约束自由度对应的行列）
   - 求解线性方程组 K*u = F（使用np.linalg.solve）
   - 从位移计算杆件内力
   - 平面刚架必须计算局部杆端力：轴力、剪力、弯矩
   - 计算支座反力
   - 对 space_beam_plate，生成精简驱动代码并调用 tools.mixed_fem.solve_structural_model；严禁由语言模型重新编写12×12或24×24矩阵

2. **代码结构**：
   ```python
   import json

   # 1. 输入数据
   nodes = {{...}}  # 节点坐标
   elements = [...]  # 杆件连接
   E, A = ...  # 材料参数；刚架还需 I
   loads = {{...}}  # 节点荷载
   supports = {{...}}  # 支座约束
   
   # 2. 初始化总体刚度矩阵和荷载向量
   n_dof = 2 * n_nodes
   K = np.zeros((n_dof, n_dof))
   F = np.zeros(n_dof)
   
   # 3. 循环组装单元刚度矩阵
   for element in elements:
       # 计算角度、长度
       # 建立局部刚度矩阵
       # 坐标转换
       # 叠加到总体矩阵
   
   # 4. 施加荷载
   
   # 5. 处理边界条件（删除行列或置1法）
   
   # 6. 求解位移
   u = np.linalg.solve(K_reduced, F_reduced)
   
   # 7. 计算杆件内力
   
   # 8. 计算支座反力
   
   # 9. 输出结果
   
   # 10. 绘图
   ```

3. **必需功能**：
   - 打印总体刚度矩阵（前几行展示结构）
   - 打印节点位移
   - 打印杆件内力
   - 打印支座反力
   - 在普通文本输出之外，必须打印一段机器可读JSON用于确定性力学验证
   - 绘制结构图：杆件、节点、内力或杆端力标注、支座符号
   - 保存图片为 'force_diagram.png'

4. **结构化验证输出（强制）**：
   - 代码末尾必须构造 analysis_result，并使用以下固定前缀输出：
   ```python
   analysis_result = {{
       "node_displacements": [
           {{"node_id": 1, "ux": 0.0, "uy": 0.0, "theta": 0.0}}
       ],
       "member_forces": [
           {{"member_id": 1, "force": 123.45, "sign_convention": "positive_tension"}}
       ],
       "element_end_forces": [
           {{"member_id": 1, "n_i": 0.0, "v_i": 0.0, "m_i": 0.0, "n_j": 0.0, "v_j": 0.0, "m_j": 0.0}}
       ],
       "support_reactions": [
           {{"node_id": 1, "rx": 0.0, "ry": 100.0}}
       ],
       "stiffness_checks": {{
           "global_symmetry_error": 0.0,
           "reduced_rank": 3,
           "reduced_size": 3,
           "condition_number": 123.45
       }},
       "units": {{"force": "N"}},
       "tolerance": 1e-6
   }}
   print("STRUCTURE_RESULT_JSON:" + json.dumps(analysis_result, ensure_ascii=False))
   ```
   - node_displacements 必须包含每个节点位移；桁架包含ux、uy，刚架包含ux、uy、theta
   - 平面桁架必须输出 member_forces，正值表示拉力，负值表示压力
   - 平面刚架必须输出 element_end_forces，包含每个单元局部杆端轴力、剪力、弯矩
   - support_reactions 必须包含所有支座反力分量；没有反力的方向填0
   - stiffness_checks 必须包含总体刚度矩阵对称误差、约束后刚度矩阵秩、矩阵规模和条件数
   - STRUCTURE_RESULT_JSON 必须是单个合法JSON对象，不能省略
   - space_beam_plate 的 node_displacements 必须包含 ux、uy、uz、rx、ry、rz，并同时输出 element_end_forces、plate_resultants、equilibrium_checks、energy_checks

5. **库使用**：
   - numpy (已导入为 np)
   - matplotlib.pyplot (已导入为 plt)
   - json (如未预导入，请在代码中 import json)
   - 中文字体已预设为微软雅黑

6. **格式要求**：
   - 输出纯Python代码，不加markdown标记
   - 包含详细注释说明矩阵操作
   - 确保代码语法完整
   - 代码长度控制在250行以内
"""

VERIFY_PROMPT = """验证计算结果的正确性。

计算结果：
{execution_result}

结构数据：
{parsed_problem}

推导数据：
{derivation}

请执行以下验证：

1. **节点平衡检验**：
   - 对每个节点，计算汇交于该节点的所有力（杆件内力+外荷载+支座反力）
   - 检查ΣFx = 0 和 ΣFy = 0（容差：1e-6）
   - 如果不平衡，计算误差值

2. **整体平衡检验**：
   - 检查整体ΣFx、ΣFy、ΣM是否为零

3. **物理合理性**：
   - 检查是否有异常大的内力值
   - 对 space_beam_plate 检查三向力、三向力矩、约束方程残差、能量一致性，以及两类单元结果覆盖率

请以以下格式返回验证结果：
```json
{{
  "passed": true/false,
  "error_type": "node_unbalanced/overall_unbalanced/singular_matrix/missing_json_output/runtime_error/validation_error",
  "node_balance": [
    {{"node_id": 1, "fx_sum": 0.0, "fy_sum": 0.0, "balanced": true}},
    ...
  ],
  "overall_balance": {{"fx": 0.0, "fy": 0.0, "moment": 0.0}},
  "errors": [],
  "feedback": "如果验证失败，提供具体的错误反馈，指出哪个节点不平衡，差值是多少，建议检查哪些杆件"
}}
```"""


REPORT_PROMPT = """生成一份突出有限元分析过程的杆系结构计算报告。

所有数据：
- 用户输入：{user_input}
- 解析结果：{parsed_problem}
- 求解方案：{solution_plan}
- 推导过程：{derivation}
- 执行结果：{execution_result}
- 验证结果：{verification}

报告目标：
- 把报告写成“有限元建模、求解和校核报告”，而不是普通文字总结。
- 明确说明模型如何从自然语言输入转化为有限元模型：节点、单元、自由度、材料、截面、支座、荷载。
- 明确说明采用的有限元单元、刚度矩阵、坐标转换、总体矩阵组装、边界条件和求解方程。
- 结果部分必须围绕节点位移、单元内力、支座反力和数值校核展开。
- 不要使用“静定性分析”作为主章节；本框架采用直接刚度法，静定或超静定均按同一有限元流程求解。
- 不要把报告重点写成结构优化建议。若需要建议，只能放在结论末尾且必须简短。

必须按照以下 7 个章节生成 Markdown 报告：

1. **分析对象与建模范围**
   - 1.1 工程问题概述
   - 1.2 有限元建模假定：分析类型、单元类型、节点自由度、材料模型、单位体系
   - 1.3 模型规模：节点数、单元数、总自由度数、约束自由度数、自由自由度数

2. **有限元模型输入**
   - 2.1 节点坐标
   - 2.2 单元连接与属性：长度、截面组或构件类型；方向余弦建议放在表格外单独说明
   - 2.3 材料与截面参数：E、A；刚架还必须包括 I 和截面分组
   - 2.4 支座约束：桁架列 ux/uy，刚架列 ux/uy/theta
   - 2.5 外荷载：Fx、Fy、Mz，单位统一为 N 和 N·m

3. **有限元方程建立**
   - 3.1 自由度编号
   - 3.2 单元刚度矩阵
   - 3.3 坐标转换与总体刚度组装
   - 3.4 边界条件与求解方程 $K_{{ff}}u_f=F_f$
   - 对平面桁架，说明二维杆单元轴向刚度。
   - 对平面刚架，说明二维梁柱单元 6x6 刚度矩阵和转角自由度。

4. **数值求解与后处理**
   - 4.1 节点位移：桁架输出 ux/uy；刚架输出 ux/uy/theta
   - 4.2 单元内力：桁架输出轴力 N；刚架输出 Ni、Vi、Mi、Nj、Vj、Mj
   - 4.3 支座反力：Rx、Ry；刚架还包括 Mz
   - 4.4 极值结果摘要：最大水平位移、最大竖向位移、最大轴力，刚架还包括最大弯矩

5. **结构可视化**
   - 使用图片路径：![受力图](images/force_diagram.png)
   - 如果执行结果没有生成图片，不要编造图片细节，只说明当前报告未包含可视化图。

6. **有限元结果校核**
   - 6.1 刚度矩阵检查：对称性、约束后矩阵秩、条件数
   - 6.2 方程残差与能量一致性：$\\|K_{{ff}}u_f-F_f\\|_\\infty$、应变能、外力功、能量相对误差
   - 6.3 平衡校核：$\\sum F_x$、$\\sum F_y$、$\\sum M_z$
   - 6.4 节点或构件平衡抽查：结合 verification 中的 node_balance 或 checks，给出依据

7. **结论**
   - 7.1 有限元模型结论：模型信息是否完整
   - 7.2 计算结果结论：最大位移、主要内力、主要支座反力
   - 7.3 可靠性说明：刚度矩阵、方程残差、能量一致性、整体平衡和节点平衡是否通过

数据使用规则：
- 优先使用 execution_result.structured_result 中的结构化结果；若该字段为空，可从 stdout 中可见结果总结，但不得编造数值。
- 优先使用 verification 中的 stiffness_checks、overall_balance、node_balance、max_node_error、max_overall_error 和 checks。
- 表格可以只列关键结果或前若干项，但必须说明“完整结果来自结构化输出”；不要声称列出了全部结果，除非确实列全。
- 对缺失数据要写“未在执行结果中提供”，不要自行补值。
- 单位必须明确。内部计算通常采用 N、m、Pa；如换算为 kN 或 mm，必须在表头中写明。
- 桁架不要报告弯矩和转角；刚架不要只报告轴力，必须体现转角自由度和杆端力。
- 空间梁-平板壳报告必须列出六自由度节点位移、空间梁端力、板壳膜力/弯矩/剪力、六分量反力和三维平衡校核。
- 不要再次引入与当前模型无关的 Abaqus 对比，除非输入数据里明确包含 Abaqus 结果。
- 为保证 PDF 可读性，表格不要超过 5 列；不要在表格单元格中放入较长公式、多个数学表达式或换行表达式。方向余弦、单元公式、连接规则应放在表格下方用短句说明。

{verification_warning}

**格式要求（确保PDF正确生成）：**
- 图片路径必须使用：images/force_diagram.png（不要使用force_diagram.png）
- 使用纯文本符号替代emoji：用"[通过]"、"[未通过]"、"[警告]"，不要使用emoji
- 上标用LaTeX格式如$10^9$、$10^{{-4}}$等，不要用⁹⁻⁴字符
- 约等于用LaTeX $\\approx$，不要用≈符号
- 箭头用文字"向上/向下"或LaTeX $\\uparrow$/$\\downarrow$等
- 对勾用"[OK]"或LaTeX $\\checkmark$，不要用✓符号

请生成专业、清晰、可审查的 Markdown 有限元分析报告。"""
