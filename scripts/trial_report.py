"""Build a traceable Markdown report from a verified embedded-trial-v1 directory."""
import argparse
from html import escape
from pathlib import Path
import re

if __package__:
    from . import trial_io as t
else:
    import trial_io as t


def text(value):
    return re.sub(r'([\\`*{}\[\]()|_#!])',r'\\\1',escape(' '.join(str(value).split()),quote=False))


def summary(items):
    return 'fail' if 'fail' in items else 'pass' if items and all(v=='pass' for v in items) else 'inconclusive'


def report(root):
    spec, hashes = t.check(root,'testing')
    results = t.load(root/'regression.json')
    findings = t.load(root/'findings.json')['runs']
    runs = spec['comparison']['runs']
    comparisons = t.load(root/'analysis/comparisons.json')['results']
    t.require(results['verdict']==summary([r['verdict'] for r in results['runs']]),'incorrect final verdict')
    terms = {'pass':'通过','fail':'未通过','inconclusive':'证据不足'}
    layers = {'simulation':'仿真','host':'主机','board':'实板'}
    t.require(len(results['runs'])==len(findings)==len(runs)-1 and results['environment']==spec['environment'],
              'inconsistent report inputs')
    lines = ['# '+text(spec['experiment_id'])+' 回归记录','',
             f"本次{layers[spec['environment']]}回归的验收结论为**{terms[results['verdict']]}**。判定范围限于列出的指标与工况。",
             '', '基准构建为 '+text(runs[0]['build'])+'。本轮变更为'+text(spec['change'])+'。',
             '', '回退方法为'+text(spec['rollback'])+'。','']
    for i,run in enumerate(runs):
        lines.append(f"- [第 {i} 轮原始测量副本](run-{i}/samples.csv) 的工况为 "+
                     '、'.join(f'{text(k)} = {text(v)}' for k,v in run['condition'].items())+'。')
        if run.get('elf_sha256'):
            lines.append(f"  构建文件 SHA-256 为 {text(run['elf_sha256'])}。")
    lines.append('')
    for i,(r,h) in enumerate(zip(results['runs'],findings),1):
        t.require(r['run']==h['run']==i and [v['criterion'] for v in r['criteria']]==spec['criteria'],'wrong run or criteria')
        pair = comparisons[i-1]
        t.require(r['verdict']==summary([v['status'] for v in r['criteria']]), 'incorrect run verdict')
        lines += [f"## 候选构建 {text(runs[i]['build'])}（{terms[r['verdict']]}）",'',
                  '| 用例 | 指标 | 基准值 | 候选值 | 判据单位 | 下限 | 上限 | 实际值 | 判定 |',
                  '| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | --- |']
        notes = []
        for v in r['criteria']:
            rule = v['criterion']
            group,key = rule['metric']
            raw = pair.get('metrics',{}).get(group,{}).get(key,{})
            t.require(v['id']==rule['id'],'criterion ID mismatch')
            if v['status']!='inconclusive':
                actual = raw[rule['field']]
                t.require(pair['comparable'] and t.number(actual) and v['value']==actual, 'result differs from observation')
                accepted = rule.get('min',actual)<=actual<=rule.get('max',actual)
                t.require(v['status']==('pass' if accepted else 'fail'),'criterion verdict mismatch')
            values = [format(raw[k],'.8g') if t.number(raw.get(k)) else '—' for k in ('before','after')]
            row = [v['id'],'.'.join(rule['metric'])+' '+rule['field'],*values,rule['unit'],rule.get('min','—'),
                   rule.get('max','—'),format(v['value'],'.8g') if 'value' in v else '—',terms[v['status']]]
            lines.append('| '+' | '.join(map(text,row))+' |')
            if 'reason' in v:
                notes.append(text(v['id'])+' 缺少有效结果。'+text(v['reason']))
        lines += ['', *notes, '']
        if h['state']!='incomparable':
            lines.append(f'[查看第 {i} 轮逐点配对数据](analysis/pair-{i}/aligned.csv)')
            lines.append('')
        for item in h.get('hypotheses',[]):
            labels = {'insufficient':'证据不足','supported':'符合观测条件','mixed':'证据不一致',
                      'symptom_cleared':'本轮未再观察到该症状','counterevidence':'有反证'}
            lines += ['- '+text(item['hypothesis'])+'，'+labels[item['state']]+'。'+text(item['discriminator'])]
        if h.get('missing'):
            lines += ['', '建议补采 '+text('、'.join(h['missing']))+'。']
        lines += ['']
    lines += ['## 核查依据','','各项假设仍需独立验证。指标变化只能说明上述试验的观测结果。','']
    for name,digest in hashes.items():
        lines += [f'- [{name}]({name}) 的 SHA-256 为 `{digest}`。']
    return '\n'.join(lines)+'\n',hashes


def write(root):
    body,evidence = report(root)
    with (root/'report.md').open('x', encoding='utf8', newline='\n') as out:
        out.write(body)
    t.save(root/'report.json',dict(evidence=evidence,markdown_sha256=t.sha(root/'report.md')))


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trial',type=Path)
    a = cli.parse_args()
    try:
        write(a.trial)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        cli.error(str(exc))
