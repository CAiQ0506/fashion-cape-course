"""Count actual rendered prose lines by matching Chinese paragraph text to PDF glyphs."""
from pathlib import Path
from difflib import SequenceMatcher
import argparse,csv,json,re
import pymupdf
from docx import Document

ROOT=Path(__file__).resolve().parents[1]
CN=re.compile(r'[\u4e00-\u9fff]')
def chinese(text):return ''.join(CN.findall(text))

def extract_source(path):
    lines=path.read_text(encoding='utf-8').splitlines();records=[];active=False;env=[];buf=[];start=None;section=''
    def flush(end):
        nonlocal buf,start
        if buf:
            records.append({'id':f'P{len(records)+1:03}','section':section,'start':start,'end':end,'text':'\n'.join(buf)})
            buf=[];start=None
    for i,line in enumerate(lines):
        if line.startswith('\\section{引言}'):active=True
        if not active:continue
        heading=line.startswith(('\\section','\\subsection'))
        if heading:
            flush(i);section=re.sub(r'^\\\w+\*?\{(.*)\}$',r'\1',line)
        events=re.findall(r'\\(begin|end)\{([^}]+)\}',line);inside=bool(env)
        for kind,name in events:
            if name=='document':continue
            if kind=='begin':env.append(name)
            elif name in env:
                while env:
                    if env.pop()==name:break
        if inside or events or heading or not line.strip() or line.lstrip().startswith('\\'):
            flush(i);continue
        if re.match(r'[\u4e00-\u9fffA-Za-z0-9]',line):
            if start is None:start=i
            buf.append(line)
        else:flush(i)
    flush(len(lines));return records

def glyph_stream(path):
    text=[];keys=[]
    with pymupdf.open(path) as document:
        for page_number,page in enumerate(document,1):
            for block in page.get_text('rawdict',flags=pymupdf.TEXTFLAGS_TEXT)['blocks']:
                for line in block.get('lines',[]):
                    for span in line['spans']:
                        # Captions/tables use smaller type; floating captions can interrupt
                        # a page-spanning prose suffix in PDF content-stream order.
                        if span['size']<10.4:continue
                        for character in span['chars']:
                            if CN.fullmatch(character['c']):
                                text.append(character['c']);keys.append((page_number,round(character['origin'][1],1)))
    return ''.join(text),keys

def match_lines(target,stream,keys,minimum):
    found=stream.find(target,minimum)
    if found>=0:
        positions=range(found,found+len(target));end=found+len(target)
    else:
        size=min(15,len(target));found=stream.find(target[:size],minimum)
        if found<0:raise ValueError(('Missing paragraph prefix',target[:35]))
        end_at=stream.find(target[-size:],found+max(0,len(target)-size-5))
        if end_at<0:raise ValueError(('Missing paragraph suffix',target[-35:]))
        end=end_at+size;window=stream[found:end]
        alignment=SequenceMatcher(None,target,window,autojunk=False)
        matches=alignment.get_matching_blocks();coverage=sum(m.size for m in matches)/len(target)
        if coverage<.97:raise ValueError(('Paragraph mismatch',coverage,target[:35]))
        positions=[found+m.b+j for m in matches for j in range(m.size)]
    rows={keys[i] for i in positions};return len(rows),sorted({k[0] for k in rows}),end

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source',default='report/main.tex');parser.add_argument('--docx',default='report/课程论文.docx');parser.add_argument('--pdf',default='report/main.pdf');parser.add_argument('--word-pdf',default='results/qa/word_gallery_final/课程论文.pdf');parser.add_argument('--out',default='results/paragraph_length_audit');args=parser.parse_args()
    source=extract_source(ROOT/args.source);document=Document(ROOT/args.docx)
    candidates=[(i,chinese(p.text),p.text) for i,p in enumerate(document.paragraphs) if chinese(p.text)]
    streams=[glyph_stream(ROOT/args.pdf),glyph_stream(ROOT/args.word_pdf)];offsets=[0,0];records=[]
    for paragraph in source:
        key=chinese(paragraph['text']);size=min(12,len(key))
        hits=[p for p in candidates if p[1].startswith(key[:size]) and p[1].endswith(key[-size:])]
        if len(hits)!=1:raise ValueError(('Source/DOCX paragraph mismatch',paragraph['id'],paragraph['text'][:45],[(p[0],p[2][:50]) for p in hits]))
        _,target,plain=hits[0];row={'id':paragraph['id'],'section':paragraph['section'],'text':plain}
        for i,label in enumerate(['pdf','word']):
            count,pages,offsets[i]=match_lines(target,*streams[i],offsets[i]);row[label+'_lines']=count;row[label+'_pages']=pages
        records.append(row)
    failures=[]
    for row in records:
        if min(row['pdf_lines'],row['word_lines'])<5:failures.append({'paragraph':row['id'],'reason':'fewer_than_five_lines','pdf_lines':row['pdf_lines'],'word_lines':row['word_lines']})
    for left,right in zip(records,records[1:]):
        differences={label:abs(left[label+'_lines']-right[label+'_lines']) for label in ['pdf','word']}
        right['gap_previous_pdf']=differences['pdf'];right['gap_previous_word']=differences['word']
        if min(differences.values())<4:failures.append({'left':left['id'],'right':right['id'],'gaps':differences})
    output=ROOT/args.out;output.parent.mkdir(exist_ok=True,parents=True)
    output.with_suffix('.json').write_text(json.dumps({'scope':'Narrative prose only; headings, abstracts, captions, tables, equations, code and bibliography excluded. Counts are actual lines containing prose glyphs, including page-spanning paragraphs.','paragraphs':records,'failures':failures,'minimum_paragraph_lines':5,'minimum_required_gap':4,'passed':not failures},ensure_ascii=False,indent=2),encoding='utf-8')
    with output.with_suffix('.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['ID','章节','PDF行数','Word行数','与前段PDF行数差','与前段Word行数差','段首'])
        for row in records:writer.writerow([row['id'],row['section'],row['pdf_lines'],row['word_lines'],row.get('gap_previous_pdf',''),row.get('gap_previous_word',''),row['text'][:30]])
    print('Paragraphs:',len(records),'Violations:',len(failures))
    for row in records:print(row['id'],row['pdf_lines'],row['word_lines'],row['section'],row['text'][:20])

if __name__=='__main__':main()
