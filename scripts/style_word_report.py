"""Apply a restrained academic page and three-line table system to Pandoc output."""
from docx.shared import Cm,Emu,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.text.run import Run
import re

TABLE_COLUMN_FRACTIONS = {
    'tab:related': (.19, .25, .56),
    'tab:benchmark': (.26, .15, .13, .14, .15, .17),
    'tab:ablation': (.35, .14, .12, .20, .19),
    'tab:pairedmetrics': (.18, .15, .29, .19, .19),
    'tab:classsupport': (.18, .20, .22, .22, .18),
    'tab:occupancy': (.12, .25, .13, .16, .17, .17),
    'tab:latency': (.35, .16, .17, .16, .16),
    'tab:web': (.35, .14, .16, .18, .17),
}


def set_table_width(table, width, fractions):
    """Use a fixed grid so the outer rules meet the text margins exactly."""
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    properties = table._tbl.tblPr
    preferred = properties.find(qn('w:tblW'))
    preferred.set(qn('w:type'), 'dxa')
    preferred.set(qn('w:w'), str(Emu(width).twips))
    for column, fraction in zip(table.columns, fractions, strict=True):
        column.width = Emu(round(width * fraction))
        for cell in column.cells:
            cell.width = column.width


def arrange_result_tables(doc, table_labels, paired_labels):
    section = doc.sections[0]
    body_width = section.page_width - section.left_margin - section.right_margin
    tables = doc.tables
    by_label = {label: tables[number - 1] for number, label in table_labels.items()}
    paired = {label for labels in paired_labels for label in labels}

    for number, table in enumerate(tables, 1):
        label = table_labels.get(number)
        default = (1 / len(table.columns),) * len(table.columns)
        fractions = TABLE_COLUMN_FRACTIONS.get(label, (.58, .42) if len(table.columns) == 2 else default)
        set_table_width(table, round(.48 * body_width) if label in paired else body_width, fractions)
        if label in paired:
            for row in table.rows:
                row.height = Pt(20)
                row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
                for cell in row.cells:
                    margins = cell._tc.get_or_add_tcPr().find(qn('w:tcMar'))
                    if margins is not None:
                        for edge in ('top', 'left', 'bottom', 'right'):
                            margins.find(qn(f'w:{edge}')).set(qn('w:w'), '45')
                    for paragraph in cell.paragraphs:
                        paragraph.paragraph_format.line_spacing = Pt(11.4)

    for left_label, right_label in paired_labels:
        left, right = by_label[left_label], by_label[right_label]
        captions = [table._tbl.getprevious() for table in (left, right)]
        if any(caption is None or caption.tag != qn('w:p') for caption in captions):
            raise ValueError(f'Missing table captions for {left_label} and {right_label}')

        layout = doc.add_table(rows=1, cols=3)
        set_table_width(layout, body_width, (.48, .04, .48))
        margins = OxmlElement('w:tblCellMar')
        for edge in ('top', 'left', 'bottom', 'right'):
            margin = OxmlElement(f'w:{edge}')
            margin.set(qn('w:w'), '0')
            margin.set(qn('w:type'), 'dxa')
            margins.append(margin)
        layout._tbl.tblPr.insert_element_before(margins, 'w:tblLook')
        layout.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        captions[0].addprevious(layout._tbl)
        for index, table, caption in zip((0, 2), (left, right), captions, strict=True):
            cell = layout.cell(0, index)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            cell._tc.insert(-1, caption)
            cell._tc.insert(-1, table._tbl)
        for cell in layout.rows[0].cells:
            spacer = cell.paragraphs[-1].paragraph_format
            spacer.space_after = Pt(0)
            spacer.space_before = Pt(0)
            spacer.line_spacing = Pt(1)


def style_report(doc, table_labels, paired_labels):
    for section in doc.sections:
        section.top_margin=Cm(1.9);section.bottom_margin=Cm(1.85)
        section.left_margin=Cm(2.15);section.right_margin=Cm(2.15)
        section.footer_distance=Cm(.85)
        footer=section.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER;footer.clear()
        field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
    for name in ['Normal','Body Text','First Paragraph']:
        if name in doc.styles:
            s=doc.styles[name];s.font.size=Pt(10.5);s.paragraph_format.line_spacing=Pt(14.4);s.paragraph_format.space_after=Pt(0)
            s.paragraph_format.line_spacing_rule=WD_LINE_SPACING.EXACTLY
            s.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
            s.paragraph_format.first_line_indent=Pt(21)
            s.paragraph_format.widow_control=True
    for name,size,before,after in [('Title',17,0,6),('Heading 1',12,8,4),('Heading 2',11,5,3),('Heading 3',10.5,4,2)]:
        s=doc.styles[name];s.font.size=Pt(size);s.font.bold=False;s.font.italic=False;s.paragraph_format.space_before=Pt(before);s.paragraph_format.space_after=Pt(after);s.paragraph_format.keep_with_next=True
        s.paragraph_format.first_line_indent=Pt(0)
        if name=='Title':s.paragraph_format.line_spacing=1.12
    fig_no=0;table_no=0
    front_matter=True
    for p in doc.paragraphs:
        style=p.style.name
        if style.startswith('Heading'):
            front_matter=False
        if front_matter:
            text_without_spaces=re.sub(r'\s+','',p.text)
            p.paragraph_format.first_line_indent=Pt(0)
            p.paragraph_format.space_before=Pt(0)
            if style in ['Title','Author','Date']:
                p.alignment=WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_after=Pt(6 if style in ['Title','Date'] else 3)
            elif p.text:
                # Match the manuscript body: SimSun 10.5 pt and exact 14.4 pt leading.
                p.paragraph_format.space_before=Pt(0)
                p.paragraph_format.space_after=Pt(0)
                p.paragraph_format.line_spacing_rule=WD_LINE_SPACING.EXACTLY
                p.paragraph_format.line_spacing=Pt(14.4)
                p.paragraph_format.first_line_indent=Pt(21)
                p.paragraph_format.keep_with_next=False
                p.paragraph_format.keep_together=False
                p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
                for run in p.runs:
                    run.font.size=Pt(10.5)
                if text_without_spaces=='摘要':
                    if p.runs:p.runs[0].text='摘　要'
                    p.alignment=WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.first_line_indent=Pt(0)
                    p.paragraph_format.space_before=Pt(4)
                    p.paragraph_format.space_after=Pt(4)
                    p.paragraph_format.keep_with_next=True
                elif text_without_spaces.startswith('关键词'):
                    if p.runs and p.runs[0].text.strip()=='关键词':p.runs[0].text='关键词\u2002'
                    p.paragraph_format.first_line_indent=Pt(0)
                    p.paragraph_format.space_before=Pt(4)
                    p.paragraph_format.keep_together=True
        if style=='Heading 1' and re.sub(r'\s+','',p.text).endswith('引言'):
            p.paragraph_format.page_break_before=True
        if style in ['Title','Author','Date'] or style.startswith('Heading'):
            for run in p.runs:run.font.bold=False
        if style.startswith('Heading'):
            for run in p.runs:
                if run.text=='\t':run.text='\u2002'
        if style in ['Image Caption','Figure Caption','Caption','Table Caption']:
            # Pandoc uses Image Caption and Table Caption for these TeX floats.
            is_table=style=='Table Caption'
            if is_table:table_no+=1;prefix=f'表 {table_no}  '
            else:fig_no+=1;prefix=f'图 {fig_no}  '
            if not p.text.startswith(('图 ','表 ')):
                run=OxmlElement('w:r');txt=OxmlElement('w:t');txt.set(qn('xml:space'),'preserve');txt.text=prefix;run.append(txt)
                p._p.insert(1 if p._p.pPr is not None else 0, run)
            p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent=Pt(0)
            p.paragraph_format.line_spacing=1.08;p.paragraph_format.space_before=Pt(7 if is_table else 3);p.paragraph_format.space_after=Pt(6);p.paragraph_format.keep_with_next=is_table
            for run in p.runs:run.font.italic=False;run.font.size=Pt(8.5);run.font.color.rgb=RGBColor(0,0,0)
        if any(run._r.xpath('.//w:drawing') for run in p.runs):
            p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.keep_with_next=True;p.paragraph_format.space_after=Pt(2)
            p.paragraph_format.space_before=Pt(6)
            p.paragraph_format.line_spacing_rule=WD_LINE_SPACING.AT_LEAST
            p.paragraph_format.line_spacing=Pt(14.4)
            p.paragraph_format.left_indent=Pt(0)
            p.paragraph_format.right_indent=Pt(0)
            p.paragraph_format.first_line_indent=Pt(0)
        if p.text.startswith('安装CUDA环境并准备数据后'):
            p.paragraph_format.keep_with_next=True
        if p.text.startswith('成员信息与实际分工'):
            p.paragraph_format.keep_with_next=True
        if p._p.xpath('.//m:oMath'):
            p.paragraph_format.line_spacing_rule=WD_LINE_SPACING.AT_LEAST
            p.paragraph_format.line_spacing=Pt(14.4)
        if style=='Source Code':
            p.alignment=WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent=Pt(0)
            p.paragraph_format.keep_together=True
            p.paragraph_format.left_indent=Cm(.2);p.paragraph_format.line_spacing=Pt(9.5)
            for run in p.runs:run.font.size=Pt(8)
        if style=='Bibliography':
            p.paragraph_format.line_spacing=Pt(10.5);p.paragraph_format.space_after=Pt(1)
            p.paragraph_format.first_line_indent=Pt(0)
            for run in p.runs:run.font.size=Pt(9)
        for element in p._p.xpath('.//w:hyperlink/w:r'):
            link_run = Run(element, p)
            link_run.font.color.rgb = RGBColor(0, 0, 0)
            if style == 'Bibliography':link_run.font.size = Pt(9)
    for number, table in enumerate(doc.tables, 1):
        class_support = table_labels.get(number) == 'tab:classsupport'
        member_table = any('实际承担成员' in cell.text for row in table.rows for cell in row.cells)
        cell_spacing = Pt(.5 if member_table else (1 if class_support else 2))
        table.autofit=True
        tablepr=table._tbl.tblPr
        for node in list(tablepr):
            if node.tag in [qn('w:tblBorders'),qn('w:shd')]:tablepr.remove(node)
        borders=OxmlElement('w:tblBorders')
        for side in ['top','bottom','left','right','insideH','insideV']:
            node=OxmlElement('w:'+side);node.set(qn('w:val'),'single' if side in ['top','bottom'] else 'nil');node.set(qn('w:sz'),'8');node.set(qn('w:color'),'52616D');borders.append(node)
        tablepr.append(borders)
        for i,row in enumerate(table.rows):
            prevent=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(prevent)
            for cell in row.cells:
                cp=cell._tc.get_or_add_tcPr()
                if member_table:
                    for margin in cp.xpath('./w:tcMar/w:top|./w:tcMar/w:bottom'):
                        margin.set(qn('w:w'), '45')
                for node in list(cp):
                    if node.tag in [qn('w:tcBorders'),qn('w:shd')]:cp.remove(node)
                if i==0:
                    cb=OxmlElement('w:tcBorders');bottom=OxmlElement('w:bottom');bottom.set(qn('w:val'),'single');bottom.set(qn('w:sz'),'4');bottom.set(qn('w:color'),'8A959E');cb.append(bottom);cp.append(cb)
                for p in cell.paragraphs:
                    p.paragraph_format.line_spacing=Pt(11.4) if member_table else (Pt(12) if class_support else 1.12)
                    p.paragraph_format.space_before=cell_spacing;p.paragraph_format.space_after=cell_spacing
                    p.paragraph_format.first_line_indent=Pt(0)
                    if len(table.rows) <= 7:
                        p.paragraph_format.keep_with_next = i < len(table.rows) - 1
                    elif i == 0:
                        p.paragraph_format.keep_with_next = True
                    for run in p.runs:run.font.size=Pt(8.5);run.bold=i==0;run.font.italic=False
    section = doc.sections[0]
    body_width = section.page_width - section.left_margin - section.right_margin
    for shape in doc.inline_shapes:
        shape.height = round(shape.height * body_width / shape.width)
        shape.width = body_width
        # Explicit distances keep full-width figures inside the margins in Word renderers.
        for side in ('distL', 'distR', 'distT', 'distB'):
            shape._inline.set(side, '0')
    arrange_result_tables(doc, table_labels, paired_labels)
    # Set source colors explicitly so themes cannot turn headings or links blue.
    for style in doc.styles:
        if hasattr(style,'font'):
            style.font.color.rgb=RGBColor(0,0,0)
            style.font.name='SimSun'
            fonts=style.element.get_or_add_rPr().get_or_add_rFonts()
            fonts.attrib.clear()
            for role in ('ascii','hAnsi','eastAsia','cs'):
                fonts.set(qn('w:'+role),'SimSun')
    roots=[doc.element, doc.styles.element]
    for section in doc.sections:
        roots.extend((section.header._element, section.footer._element))
    for root in roots:
        for fonts in root.xpath('.//w:rFonts'):
            fonts.attrib.clear()
            for role in ('ascii','hAnsi','eastAsia','cs'):
                fonts.set(qn('w:'+role),'SimSun')
        for color in root.xpath('.//w:color'):
            color.attrib.clear()
            color.set(qn('w:val'),'000000')
    for mathfont in doc.settings.element.xpath('.//m:mathFont'):
        mathfont.set(qn('m:val'),'Cambria Math')
    # Restore mathematical italics and OpenType MATH metrics independently of prose.
    for run in doc.element.xpath('.//m:r'):
        math_properties=run.find(qn('m:rPr'))
        if math_properties is None:
            math_properties=OxmlElement('m:rPr');run.insert(0,math_properties)
        for normal in list(math_properties.findall(qn('m:nor'))):
            math_properties.remove(normal)
        operator=''.join(node.text or '' for node in run.findall(qn('m:t')))
        if operator in {'max','min','exp','log','sin','cos','IoU','Dice'} or (operator and not operator.strip()):
            math_properties.append(OxmlElement('m:nor'))
        properties=run.find(qn('w:rPr'))
        if properties is None:
            properties=OxmlElement('w:rPr');run.insert(1,properties)
        fonts=properties.find(qn('w:rFonts'))
        if fonts is None:
            fonts=OxmlElement('w:rFonts');properties.insert(0,fonts)
        fonts.attrib.clear()
        for role in ('ascii','hAnsi','eastAsia','cs'):
            fonts.set(qn('w:'+role),'Cambria Math')
    # Native editable equations centered on the text column, with right-aligned numbers.
    from docx.enum.text import WD_TAB_ALIGNMENT
    equation_number=0
    for paragraph in doc.paragraphs:
        if paragraph.text.startswith(('四站点单视图/','官网部署面对的分布','在3842张官网图上')) or (paragraph.text.startswith('表') and '汇总部署结果' in paragraph.text):
            paragraph.paragraph_format.keep_together=True
        displays=paragraph._p.xpath('./m:oMathPara')
        if not displays:continue
        equation_number+=1
        paragraph.alignment=WD_ALIGN_PARAGRAPH.LEFT
        paragraph.paragraph_format.first_line_indent=Pt(0)
        paragraph.paragraph_format.left_indent=Pt(0)
        paragraph.paragraph_format.right_indent=Pt(0)
        paragraph.paragraph_format.keep_together=True
        paragraph.paragraph_format.space_before=Pt(7)
        paragraph.paragraph_format.space_after=Pt(7)
        paragraph.paragraph_format.line_spacing_rule=WD_LINE_SPACING.AT_LEAST
        paragraph.paragraph_format.line_spacing=Pt(16)
        tabs=paragraph.paragraph_format.tab_stops;tabs.clear_all()
        tabs.add_tab_stop(body_width//2,WD_TAB_ALIGNMENT.CENTER)
        tabs.add_tab_stop(body_width,WD_TAB_ALIGNMENT.RIGHT)
        nodes=[]
        for display in displays:
            nodes.extend(display.findall(qn('m:oMath')))
            paragraph._p.remove(display)
        paragraph.add_run('\t')
        for node in nodes:paragraph._p.append(node)
        run=paragraph.add_run(f'\t({equation_number})')
        run.font.name='Cambria Math';run.font.size=Pt(10.5)
        run.font.color.rgb=RGBColor(0,0,0)
