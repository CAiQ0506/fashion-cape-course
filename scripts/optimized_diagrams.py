"""Original vector layouts for the two reviewed mechanism figures."""

import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
from pathlib import Path
import os


INK = '#17304C'
SLATE = '#5D7084'
PANEL_FILL = '#EAF0F7'
PANEL_HEIGHT_PT = 11.35
FONTS = Path(os.environ.get('WINDIR','C:/Windows')) / 'Fonts'
COLORS = {
    'input': ('#EFF4FA', '#A2B7CF'),
    'process': ('#E7F2F3', '#80A9AB'),
    'output': ('#E5ECF7', '#819DBF'),
    'optional': ('#F9EDE7', '#DBA290'),
}


def diagram(height):
    fig = plt.figure(figsize=(7.1, height), facecolor='white')
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 100), ylim=(0, 100))
    ax.set_axis_off()
    return fig, ax


def block(ax, x, y, w, h, title, detail='', role='process'):
    fill, stroke = COLORS[role]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=.13,rounding_size=1.0',
                                facecolor=fill, edgecolor=stroke, linewidth=.9))
    cx, cy = x+w/2, y+h/2
    ax.text(cx, cy+(2.6 if detail else 0), title, ha='center', va='center',
            color=INK, fontproperties=FontProperties(fname=FONTS/'msyhbd.ttc',size=10.7))
    if detail:
        ax.text(cx, cy-3.4, detail, ha='center', va='center', color=SLATE,
                fontproperties=FontProperties(fname=FONTS/'msyh.ttc',size=8.3))
    return (x, y, w, h)


def arrow(ax, start, end, optional=False):
    color = '#B0614D' if optional else SLATE
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle='-|>', mutation_scale=9,
                                 linewidth=1.12, color=color, shrinkA=1, shrinkB=1,
                                 linestyle='--' if optional else '-', zorder=4))


def connect(ax, left, right, optional=False):
    x, y, w, h = left
    u, v, _, k = right
    arrow(ax, (x+w, y+h/2), (u, v+k/2), optional=optional)


def panel_header(fig, left, bottom, width, label, title, *, right_text='', title_font=None):
    """Draw the uppercase label and pale band used by the website example panels."""
    width_pt, height_pt = fig.get_size_inches() * 72
    height = PANEL_HEIGHT_PT / height_pt
    center = bottom + height / 2
    fig.add_artist(Rectangle((left, bottom), width, height, transform=fig.transFigure,
                             facecolor=PANEL_FILL, edgecolor='none', zorder=2))
    common = {'va': 'center', 'fontsize': 8, 'fontweight': 'bold', 'color': INK}
    fig.text(left + 4.15 / width_pt, center, label.upper(), **common)
    fig.text(left + 16.1 / width_pt, center, title, fontproperties=title_font, **common)
    if right_text:
        fig.text(left + width - 4.15 / width_pt, center, right_text, ha='right', **common)


def section(ax, y, index, title):
    fig = ax.figure
    bottom = y / 100 - PANEL_HEIGHT_PT / (144 * fig.get_figheight())
    panel_header(fig, .01, bottom, .98, index, title,
                 title_font=FontProperties(fname=FONTS/'msyhbd.ttc'))


def pipeline(web_count=2000):
    fig, ax = diagram(3.15)
    section(ax, 94, 'A', '数据来源与独立评价')
    web = block(ax, 1, 70, 26, 15, '官网图片', f'{web_count:,} 张', 'input')
    clean = block(ax, 34, 70, 25, 15, '去重与标题提取')
    product = block(ax, 66, 70, 33, 15, '商品图推理', role='output')
    labels = block(ax, 1, 48, 26, 15, 'Fashionpedia', '1,158 张人工标注', 'input')
    split = block(ax, 34, 48, 25, 15, '近重复分组')
    eval_set = block(ax, 66, 48, 33, 15, '158 张校准 / 1,000 张留出', role='output')
    for left, right in [(web,clean),(clean,product),(labels,split),(split,eval_set)]:
        connect(ax,left,right)

    ax.plot([1,99],[40,40],color='#D9E1E8',lw=.8)
    section(ax, 33, 'B', '冻结模型的解析流程')
    steps = [
        block(ax,1,8,13,16,'RGB 图像',role='input'),
        block(ax,19,8,21,16,'三视图 SegFormer','512 / 翻转 512 / 384'),
        block(ax,45,8,17,16,'对齐与概率融合'),
        block(ax,67,8,12,16,'CAPE 细化'),
        block(ax,84,8,15,16,'九类服装解析',role='output'),
    ]
    for left, right in zip(steps, steps[1:]):
        connect(ax,left,right)
    return fig


def cape():
    fig, ax = diagram(3.1)
    section(ax, 94, 'A', 'CAPE 边缘传播')
    multi = block(ax,1,73,21,12,'多视图概率',role='input')
    rgb = block(ax,1,56,21,12,'RGB 图像',role='input')
    gate = block(ax,28,73,21,12,'置信度门控')
    weights = block(ax,28,56,21,12,'八邻域权重')
    update = block(ax,58,64.5,17,12,'迭代更新')
    refined = block(ax,81,64.5,18,12,'细化概率',role='output')
    connect(ax,multi,gate)
    connect(ax,rgb,weights)
    arrow(ax,(49,79),(58,73))
    arrow(ax,(49,62),(58,68))
    connect(ax,update,refined)

    ax.plot([1,99],[48,48],color='#D9E1E8',lw=.8)
    section(ax, 40, 'B', '可选标题先验')
    block(ax,38,25,24,10,'商品标题类别',role='optional')
    visual = block(ax,1,8,24,11,'细化概率',role='input')
    reweight = block(ax,38,8,24,11,'服装类内重加权')
    result = block(ax,76,8,23,11,'商品图输出',role='output')
    connect(ax,visual,reweight)
    arrow(ax,(50,25),(50,19),optional=True)
    connect(ax,reweight,result)
    return fig


def draw_diagrams(save, web_count=2000):
    save(pipeline(web_count),'pipeline_mechanism',['data/manifests/web_images.jsonl','report/main.tex'],
         'Original editable vector redesign of the data and inference pipeline.')
    save(cape(),'refinement_mechanism',['report/main.tex','assets/diagrams/refinement_mechanism.png'],
         'Original editable vector redesign of CAPE and the optional product-title branch.')
