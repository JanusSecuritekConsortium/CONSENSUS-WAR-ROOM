"""The formal look both emails share. Styles are inline because mail programs drop style sheets; nothing is downloaded."""
from __future__ import annotations

from html import escape
import re

SERIF, SANS = "Georgia,'Times New Roman',serif", 'Arial,Helvetica,sans-serif'
INK, NAVY, GREY, LINE, ALERT = '#222831', '#1f2d3d', '#5f6b7a', '#d9dee5', '#9a3412'


def paragraph(text: str, *, color=INK, size=15, italic=False, bold=False) -> str:
    look = ('font-style:italic;' if italic else '') + ('font-weight:bold;' if bold else '')
    return f'<p style="margin:0 0 14px;font:{size}px/1.55 {SANS};{look}color:{color}">{escape(text)}</p>'


def heading(name: str, note: str = '') -> str:
    line = f'<div style="font:13px/1.5 {SANS};color:{GREY};padding-top:2px">{escape(note)}</div>' if note else ''
    return (f'<div style="margin:26px 0 0;padding-bottom:8px;border-bottom:2px solid {NAVY}">'
            f'<h2 style="margin:0;font:bold 18px/1.3 {SERIF};color:{NAVY}">{escape(name)}</h2>{line}</div>')


def entry(title: str, details: str, *, alert: str = '', link: str = '') -> str:
    shown = escape(title)
    if link.startswith('https://'):
        shown = f'<a href="{escape(link, quote=True)}" style="color:{NAVY}">{shown}</a>'
    warning = f'<div style="font:bold 13px/1.5 {SANS};color:{ALERT}">{escape(alert)}</div>' if alert else ''
    return (f'<div style="padding:11px 0;border-bottom:1px solid {LINE};overflow-wrap:anywhere">'
            f'<div style="font:bold 15px/1.45 {SANS};color:{INK}">{shown}</div>'
            f'<div style="font:13px/1.5 {SANS};color:{GREY}">{escape(details)}</div>{warning}</div>')


def inline(text: str) -> str:
    """One line of Markdown as safe HTML: bold, italics and https links; anything else is shown as written."""
    shown = escape(text)
    shown = re.sub(r'\[([^\[\]]+)\]\((https://[^\s()]+)\)', rf'<a href="\2" style="color:{NAVY}">\1</a>', shown)
    shown = re.sub(r'\*\*(\S(?:.*?\S)?)\*\*', r'<strong>\1</strong>', shown)
    return re.sub(r'(?<![*\w])\*(?![\s*])([^*]*[^\s*])\*(?![*\w])', rf'<em style="color:{GREY}">\1</em>', shown)


def markdown(text: str) -> list[str]:
    """A brief written in simple Markdown as blocks for `page`. Its own title is left out; the page has one."""
    blocks = []
    for line in text.splitlines():
        line = line.strip()
        if not line or re.fullmatch(r'[-*_]{3,}', line) or line.startswith('# '):
            continue
        title = re.match(r'#{2,6}\s+(.+)', line)
        if title:
            blocks.append(heading(title[1].replace('*', '')))
            continue
        quote, item = line.startswith('>'), re.match(r'[-*]\s+(.+)', line)
        line = line.lstrip('> ') if quote else '• ' + item[1] if item else line
        if line:
            space = 14 if re.match(r'\d+\.\s', line) else 4
            blocks.append(f'<p style="margin:{space}px 0 6px;font:{13 if quote else 15}px/1.55 {SANS};'
                          f'color:{GREY if quote else INK};overflow-wrap:anywhere">{inline(line)}</p>')
    return blocks


def page(title: str, subtitle: str, blocks: list[str], *, note: str, signature: str, organisation: str = '') -> str:
    top = (f'<div style="font:12px/1.5 {SANS};letter-spacing:1px;color:#c9d3df">{escape(organisation)}</div>'
           if organisation else '')
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">\n'
            f'<title>{escape(title)}</title><body style="margin:0;padding:20px 10px;background:#eef1f5">\n'
            '<table role="presentation" align="center" cellpadding="0" cellspacing="0" '
            'style="width:100%;max-width:640px;margin:0 auto;border-collapse:collapse;background:#ffffff">\n'
            f'<tr><td style="background:{NAVY};padding:22px 28px">{top}'
            f'<h1 style="margin:0;font:bold 23px/1.3 {SERIF};color:#ffffff">{escape(title)}</h1>'
            f'<div style="font:14px/1.5 {SANS};color:#c9d3df;padding-top:4px">{escape(subtitle)}</div></td></tr>\n'
            '<tr><td style="padding:24px 28px 10px">' + '\n'.join(blocks)
            + f'<p style="margin:26px 0 18px;font:15px/1.55 {SANS};color:{INK}">Kind regards,<br>'
            f'<strong>{escape(signature)}</strong><br><span style="font-size:13px;color:{GREY}">Automated assistant</span></p>'
            f'</td></tr>\n<tr><td style="padding:14px 28px 20px;border-top:1px solid {LINE};font:12px/1.5 {SANS};color:{GREY}">'
            f'{escape(note)}<br>This is an automated message. Please do not reply.</td></tr>\n</table></body></html>\n')
