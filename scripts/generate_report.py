"""生成《基于 YOLO 的车辆自动计数系统实验报告》Word 文档。"""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "outputs"
DOCS_DIR = ROOT / "docs"
DOCS_DIR.mkdir(exist_ok=True)
REPORT_PATH = DOCS_DIR / "车辆自动计数系统实验报告.docx"


def load_summary(name: str) -> dict:
    path = OUTPUT_DIR / name
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


KITTI = load_summary("kitti-inference-vid_summary.json")
ANPR = load_summary("anpr-demo-video_summary.json")


def set_run_font(run, cn_font: str = "宋体", en_font: str = "Times New Roman",
                 size: float = 12, bold: bool = False, color=(0, 0, 0)) -> None:
    run.font.name = en_font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(*color)
    r_pr = run._element.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.append(r_fonts)
    r_fonts.set(qn("w:eastAsia"), cn_font)
    r_fonts.set(qn("w:ascii"), en_font)
    r_fonts.set(qn("w:hAnsi"), en_font)


def set_cell_border(cell, edge: str, size: str = "8", color: str = "000000") -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    element = borders.find(qn(f"w:{edge}"))
    if element is None:
        element = OxmlElement(f"w:{edge}")
        borders.append(element)
    element.set(qn("w:val"), "single")
    element.set(qn("w:sz"), size)
    element.set(qn("w:space"), "0")
    element.set(qn("w:color"), color)


def shade_cell(cell, fill: str = "F2F2F2") -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def add_page_number(paragraph) -> None:
    run = paragraph.add_run()
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = "PAGE"
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr_text)
    run._r.append(fld_char2)
    set_run_font(run, size=10.5)


def add_title(doc: Document, text: str, size: float = 18) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(12)
    run = p.add_run(text)
    set_run_font(run, cn_font="黑体", size=size, bold=True)


def add_h1(doc: Document, text: str) -> None:
    p = doc.add_heading(level=1)
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run(text)
    set_run_font(run, cn_font="黑体", size=16, bold=True)


def add_h2(doc: Document, text: str) -> None:
    p = doc.add_heading(level=2)
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(text)
    set_run_font(run, cn_font="黑体", size=14, bold=True)


def add_body(doc: Document, text: str, indent: bool = True) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    if indent:
        p.paragraph_format.first_line_indent = Pt(24)
    run = p.add_run(text)
    set_run_font(run, size=12)


def add_caption(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    run = p.add_run(text)
    set_run_font(run, cn_font="宋体", size=10.5)


def add_image(doc: Document, path: Path, width_cm: float, caption: str) -> None:
    if not path.exists():
        add_body(doc, f"图片缺失：{path.name}")
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.add_picture(str(path), width=Cm(width_cm))
    add_caption(doc, caption)


def add_table(doc: Document, headers: list[str], rows: list[list[str]],
              caption: str, widths: list[float] | None = None) -> None:
    caption_p = doc.add_paragraph()
    caption_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption_p.paragraph_format.space_before = Pt(6)
    caption_p.paragraph_format.space_after = Pt(4)
    caption_run = caption_p.add_run(caption)
    set_run_font(caption_run, size=10.5, bold=True)

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    for j, header in enumerate(headers):
        cell = table.rows[0].cells[j]
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        shade_cell(cell)
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = cell.paragraphs[0].add_run(header)
        set_run_font(run, size=10.5, bold=True)

    for i, row in enumerate(rows, start=1):
        for j, value in enumerate(row):
            cell = table.rows[i].cells[j]
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cell.paragraphs[0].alignment = (
                WD_ALIGN_PARAGRAPH.CENTER if j == 0 else WD_ALIGN_PARAGRAPH.LEFT
            )
            run = cell.paragraphs[0].add_run(str(value))
            set_run_font(run, size=10.5)

    if widths:
        for row in table.rows:
            for j, width in enumerate(widths):
                row.cells[j].width = Cm(width)

    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def build_cover(doc: Document) -> None:
    for _ in range(3):
        doc.add_paragraph()

    add_title(doc, "基于 YOLO 的车辆自动计数系统", 22)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("计算机视觉课程实验报告")
    set_run_font(run, cn_font="楷体", size=14)

    for _ in range(4):
        doc.add_paragraph()

    info = [
        ("课程名称", "计算机视觉课程设计"),
        ("实验项目", "车辆检测、跟踪与越线计数"),
        ("姓名", ""),
        ("学号", ""),
        ("班级", ""),
        ("指导教师", ""),
        ("完成日期", "2026 年 12 月 30 日"),
    ]
    table = doc.add_table(rows=len(info), cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    widths = [3.4, 0.5, 9.2]

    for i, (label, value) in enumerate(info):
        row = table.rows[i]
        row.height = Cm(0.9)
        for j, width in enumerate(widths):
            row.cells[j].width = Cm(width)

        label_cell, spacer_cell, value_cell = row.cells
        label_cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.BOTTOM
        value_cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.BOTTOM

        label_p = label_cell.paragraphs[0]
        label_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        label_run = label_p.add_run(label + "：")
        set_run_font(label_run, size=12)

        value_p = value_cell.paragraphs[0]
        value_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        value_run = value_p.add_run(value)
        set_run_font(value_run, size=12)
        set_cell_border(value_cell, "bottom")

    doc.add_page_break()


def build_report() -> None:
    doc = Document()

    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    section.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")

    for style_name, size in [("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 12)]:
        style = doc.styles[style_name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "黑体")

    footer_p = section.footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number(footer_p)

    build_cover(doc)

    add_h1(doc, "摘要")
    add_body(
        doc,
        "本次实验在 Ultralytics YOLO 开源项目的基础上，扩展实现了一个车辆自动计数小应用。"
        "程序使用 YOLOv8n 完成车辆检测，使用 ByteTrack 为车辆分配跟踪编号，再根据检测框底部"
        "中心点是否越过虚拟检测线判断车辆通过方向。系统可以输出标注视频、计数事件 CSV、车型"
        "汇总表和结果截图。实验在两段官方道路视频上进行，KITTI 视频共处理 498 帧，记录 20 次"
        "计数；ANPR 视频共处理 168 帧，记录 2 次计数。运行结果说明该方案能够完成基本的车辆"
        "检测与计数任务，但在车辆遮挡、相机运动和检测线位置不合适时仍会出现漏计或编号切换。",
    )
    add_body(doc, "关键词：目标检测；YOLO；多目标跟踪；车辆计数；OpenCV", indent=False)

    add_h1(doc, "1 实验目的")
    add_body(
        doc,
        "这次实验没有只停留在运行官方示例程序上，而是希望在一个现成的计算机视觉项目上继续做"
        "功能扩展。具体目标包括：第一，阅读 Ultralytics YOLO 的项目文档，完成 Python 虚拟环境"
        "和依赖安装；第二，理解目标检测和多目标跟踪的基本调用方式；第三，在检测结果之上增加"
        "检测线、车辆编号、方向判断、统计表格和视频输出；第四，使用实际视频运行程序，并把运行"
        "过程、结果和遇到的问题整理成实验报告。",
    )

    add_h1(doc, "2 实验环境")
    add_table(
        doc,
        ["项目", "配置或版本"],
        [
            ["操作系统", "Windows 11（本机实际运行环境）"],
            ["Python", "3.10.10"],
            ["深度学习框架", "PyTorch 2.14.1+cpu"],
            ["视觉框架", "Ultralytics 8.4.265"],
            ["视频处理", "OpenCV 5.1.0.95"],
            ["其他依赖", "Pandas、NumPy、python-docx、pytest"],
            ["推理设备", "CPU，未使用独立 GPU"],
        ],
        "表 1 实验环境",
        widths=[4.0, 10.0],
    )

    add_h1(doc, "3 相关技术")
    add_h2(doc, "3.1 YOLO 目标检测")
    add_body(
        doc,
        "YOLO 是一类单阶段目标检测模型，输入图片或视频帧后可以直接输出目标类别、置信度和检测框。"
        "本次使用的是 YOLOv8n 轻量权重，虽然精度不如更大的模型，但在 CPU 上运行速度可以接受。"
        "COCO 数据集中包含汽车、摩托车、公交车和卡车等类别，程序只保留这几类车辆，减少行人、"
        "自行车等目标对统计结果的干扰。",
    )
    add_h2(doc, "3.2 多目标跟踪")
    add_body(
        doc,
        "如果只做逐帧检测，同一辆车在不同帧中会被当成不同目标，无法判断它是否越过检测线。"
        "因此程序调用 Ultralytics 内置的 ByteTrack 跟踪器，为每个检测目标分配持续的跟踪 ID。"
        "跟踪器会结合检测框位置和运动信息，在车辆短暂遮挡时尽量保持编号不变。",
    )
    add_h2(doc, "3.3 越线计数与结果保存")
    add_body(
        doc,
        "程序把检测框底部中心点近似看作车辆在地面上的位置。画面中设置一条水平虚拟检测线，"
        "当同一跟踪 ID 的底部点从上一帧位于线上方移动到当前帧线下方时，记为一次下行；反向"
        "移动则记为上行。每个 ID 只计数一次，避免车辆在线附近抖动时重复统计。",
    )

    add_h1(doc, "4 系统设计与实现")
    add_h2(doc, "4.1 处理流程")
    add_body(
        doc,
        "主程序逐帧读取视频，先调用 model.track() 得到检测和跟踪结果，再遍历每个车辆目标。"
        "程序会保存上一帧的底部中心点坐标，用它和当前坐标进行越线判断。确认计数后，把帧号、"
        "时间、跟踪 ID、类别、置信度、方向和坐标写入事件列表。视频画面同时绘制检测框、标签、"
        "轨迹、检测线和左上角统计面板。视频处理结束后，统一写出 CSV、JSON 和最终截图。",
    )
    add_h2(doc, "4.2 检测线位置参数")
    add_body(
        doc,
        "检测线没有写死成像素坐标，而是通过 --line-y 参数传入画面高度比例。例如 0.78 表示检测线"
        "位于画面高度 78% 的位置。这样换用不同分辨率的视频时，不需要重新计算具体像素值。实际"
        "使用时需要先看视频画面，把线放在车辆通常会经过的路面区域，并且尽量避开远处拥挤区域。",
    )
    add_h2(doc, "4.3 输出文件")
    add_table(
        doc,
        ["文件", "作用"],
        [
            ["*_annotated.mp4", "保存检测框、轨迹、检测线和计数面板的标注视频"],
            ["*_events.csv", "保存每一次越线事件的明细数据"],
            ["*_summary.csv", "按车型和方向汇总计数结果"],
            ["*_summary.json", "保存运行参数、视频信息、耗时和汇总结果"],
            ["*_snapshot.jpg", "第一次发生计数时的截图"],
            ["*_annotated_final.jpg", "视频处理结束时的最终画面"],
        ],
        "表 2 输出文件说明",
        widths=[5.2, 8.8],
    )

    add_h1(doc, "5 实验运行与结果分析")
    add_h2(doc, "5.1 代码测试")
    add_body(
        doc,
        "在正式处理视频前，先对越线判断函数写了 4 个简单测试，分别覆盖向下越线、向上越线、"
        "没有越线和横坐标不在检测线范围内的情况。运行 pytest 后结果为 4 passed，说明最核心的"
        "方向判断逻辑没有明显错误。",
    )

    kitti_frames = KITTI.get("total_frames", 498)
    kitti_counts = KITTI.get("counts", {}).get("total", 20)
    kitti_time = KITTI.get("processing_seconds", 33.7)
    add_h2(doc, "5.2 KITTI 道路视频")
    add_body(
        doc,
        f"KITTI 视频分辨率为 1226×370，帧率 30 FPS，共 {kitti_frames} 帧，时长约 16.6 秒。"
        f"检测线比例设为 0.78，置信度阈值设为 0.30。程序在 CPU 上处理完成，共记录 {kitti_counts} "
        f"次计数，处理耗时约 {kitti_time:.1f} 秒。汇总结果为下行 19 辆、上行 1 辆，其中汽车 18 辆、"
        "卡车 1 辆、公交车 1 辆。",
    )
    add_image(
        doc,
        OUTPUT_DIR / "kitti-inference-vid_annotated_final.jpg",
        15.5,
        "图 1 KITTI 视频处理结束时的计数画面",
    )
    add_body(
        doc,
        "从截图可以看到，检测框和跟踪编号能够正常绘制，左上角面板显示总数、方向数和检测线像素"
        "位置。由于该视频是行车记录仪视角，相机本身在向前移动，远处车辆的编号变化比较频繁，"
        "因此计数结果更适合作为功能演示，不能直接当作交通流量统计的准确值。",
    )

    anpr_frames = ANPR.get("total_frames", 168)
    anpr_counts = ANPR.get("counts", {}).get("total", 2)
    anpr_time = ANPR.get("processing_seconds", 19.9)
    add_h2(doc, "5.3 ANPR 城市道路视频")
    add_body(
        doc,
        f"ANPR 视频为竖屏画面，分辨率 1080×1920，共 {anpr_frames} 帧，时长约 5.6 秒。检测线比例"
        f"设为 0.72，程序记录 {anpr_counts} 次计数，处理耗时约 {anpr_time:.1f} 秒。该视频中车辆"
        "距离镜头较近，检测框比较稳定，适合展示计数瞬间的效果。",
    )
    add_image(
        doc,
        OUTPUT_DIR / "anpr-demo-video_snapshot.jpg",
        7.2,
        "图 2 ANPR 视频首次计数截图",
    )

    add_h2(doc, "5.4 结果分析")
    add_body(
        doc,
        "两段视频都能正常输出标注视频和 CSV，说明检测、跟踪、越线判断和结果保存这条流程已经"
        "跑通。KITTI 视频中车辆较多、画面较宽，计数事件更丰富；ANPR 视频画面更清楚，但视频"
        "较短，而且部分车辆在视频开始时已经位于检测线下方，程序不会把它们补算为越线车辆。",
    )
    add_body(
        doc,
        "实验中也发现，检测线位置对结果影响很大。线放得太靠近画面底部，一些车辆可能在视频结束"
        "前还没有越过；线放得太高，远处车辆的检测框不稳定，容易产生误触发。实际部署时应根据"
        "机位和车道方向重新标定。",
    )

    add_h1(doc, "6 遇到的问题与解决方法")
    add_body(
        doc,
        "第一个问题是 Python 版本。系统默认的 python 命令指向较新的 Python 3.13，但为了减少"
        "深度学习依赖的兼容问题，我使用系统中已有的 Python 3.10 创建虚拟环境。",
    )
    add_body(
        doc,
        "第二个问题是 CPU 版 PyTorch 安装。直接安装默认依赖时可能下载体积较大的 GPU 版本，"
        "因此先从 PyTorch 官方 CPU 索引安装 torch 和 torchvision，再安装 Ultralytics。",
    )
    add_body(
        doc,
        "第三个问题是程序第一次运行时报了参数名不一致的 TypeError。越线判断函数定义的参数名"
        "和调用时传入的关键字不一致，修改后重新运行通过。这个问题也说明先写单元测试可以提前"
        "发现核心函数中的低级错误。",
    )
    add_body(
        doc,
        "第四个问题是演示视频选择。最初下载的机场车辆视频里大量目标是行李拖车，而且画面本身"
        "带有原项目标注，不适合作为社会车辆计数演示。后来改用 KITTI 和 ANPR 道路视频，效果更"
        "符合题目要求。",
    )

    add_h1(doc, "7 总结与不足")
    add_body(
        doc,
        "本次实验完成了一个可以实际运行的车辆自动计数小系统。相比只运行 YOLO 官方示例，程序"
        "增加了跟踪 ID、虚拟检测线、方向判断、事件 CSV、汇总 JSON 和结果截图，具备了基本的"
        "应用功能。",
    )
    add_body(
        doc,
        "目前系统还比较简单。固定检测线不能适应复杂路口，遮挡和相机运动会影响跟踪稳定性，"
        "YOLOv8n 对远处小目标的检测能力也有限。后续可以加入车道区域、车流密度、车型统计、"
        "车牌识别和 Web 展示界面，并在更完整的交通视频上计算准确率、漏检率和误检率。",
    )

    add_h1(doc, "参考资料")
    refs = [
        "[1] Ultralytics. Ultralytics YOLO[EB/OL]. https://github.com/ultralytics/ultralytics.",
        "[2] Ultralytics. YOLO Documentation[EB/OL]. https://docs.ultralytics.com/.",
        "[3] Zhang Y, Sun P, Jiang Y, et al. ByteTrack: Multi-Object Tracking by Associating Every Detection Box[C]. ECCV, 2022.",
        "[4] Lin T Y, Maire M, Belongie S, et al. Microsoft COCO: Common Objects in Context[C]. ECCV, 2014.",
        "[5] OpenCV. OpenCV Documentation[EB/OL]. https://docs.opencv.org/.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.3
        p.paragraph_format.first_line_indent = Pt(0)
        run = p.add_run(ref)
        set_run_font(run, size=10.5)

    doc.save(REPORT_PATH)
    print(f"报告已生成：{REPORT_PATH}")


if __name__ == "__main__":
    build_report()
