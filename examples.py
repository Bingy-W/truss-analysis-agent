"""
测试示例：预定义的桁架结构描述
用于快速测试系统功能
"""

EXAMPLE_1_SIMPLE_TRIANGLE = """
一个简单的三角形桁架结构：
- 节点1位于坐标原点(0, 0)，为固定支座
- 节点2位于(3, 0)，为滚动支座
- 节点3位于(1.5, 2)
- 三个节点之间都有杆件连接
- 在节点3处施加竖直向下100N的力
"""

EXAMPLE_2_RECTANGULAR = """
分析一个矩形桁架结构：
- 有4个节点，节点1在(0,0)，节点2在(4,0)，节点3在(4,3)，节点4在(0,3)
- 节点1是固定支座，节点2是滚动支座
- 杆件连接：节点1到2，1到3，1到4，2到3，3到4
- 还有对角线杆件从节点2到4
- 在节点3施加向下200N的力
"""

EXAMPLE_3_COMPLEX = """
一个复杂的桁架桥结构：
节点坐标：
- 节点1: (0, 0) - 固定支座
- 节点2: (2, 0)
- 节点3: (4, 0)
- 节点4: (6, 0) - 铰支座
- 节点5: (1, 1.5)
- 节点6: (3, 1.5)
- 节点7: (5, 1.5)

杆件连接：
- 下弦：1-2-3-4
- 上弦：5-6-7
- 竖杆：2-5, 3-6, 4-7
- 斜杆：1-5, 2-6, 3-7

荷载：
- 节点5受力：向下150N
- 节点6受力：向下150N
- 节点7受力：向下150N
"""

EXAMPLES = {
    "1": ("简单三角形桁架", EXAMPLE_1_SIMPLE_TRIANGLE),
    "2": ("矩形桁架", EXAMPLE_2_RECTANGULAR),
    "3": ("复杂桁架桥", EXAMPLE_3_COMPLEX),
}


def get_example(choice: str) -> str:
    """获取示例"""
    return EXAMPLES.get(choice, (None, None))[1]


def list_examples():
    """列出所有示例"""
    print("\n可用的测试示例：")
    print("="*60)
    for key, (name, _) in EXAMPLES.items():
        print(f"{key}. {name}")
    print("="*60)


if __name__ == "__main__":
    list_examples()
    choice = input("\n选择示例 (1-3): ").strip()
    example = get_example(choice)
    if example:
        print(f"\n示例描述：\n{example}")
    else:
        print("无效选择")
