from dataclasses import dataclass, field, replace
import hashlib
from html.parser import HTMLParser
from pathlib import Path
from uuid import uuid4

import pdfplumber
import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import Destination
from reportlab.pdfgen.canvas import Canvas

from townlight_runtime import council_packet


@dataclass
class Packet:
    id: str = field(default_factory=lambda: str(uuid4()))
    meeting_id: str = field(default_factory=lambda: str(uuid4()))
    title: str = 'City Council <agenda>'
    packet_version: int = 1
    agenda_item_ids: list = field(default_factory=list)
    snapshot_content: list = field(default_factory=list)
    source_references: list = field(default_factory=list)
    delivery_history: list = field(default_factory=list)


class Store:
    def __init__(self, packet):
        self.packet = packet
        self.versions = [packet]

    def get(self, record_id):
        assert record_id == self.packet.id
        return self.packet

    def list_for_meeting(self, meeting_id):
        assert meeting_id == self.packet.meeting_id
        return self.versions

    def record_delivery(self, *, record_id, actor, receipt):
        assert record_id == self.packet.id
        assert actor == receipt['actor']
        self.packet.delivery_history.append(receipt)
        return self.packet


class AgendaOutline(HTMLParser):
    def __init__(self):
        super().__init__()
        self.outline = []

    def handle_starttag(self, tag, attrs):
        if tag == 'html':
            assert dict(attrs)['lang'] == 'en'
        if tag in {'main', 'h1', 'h2', 'ol', 'ul', 'a'}:
            self.outline.append(tag)


def write_pdf(path, lines, size=(612, 792), hidden=()):
    """Write a one-page PDF with visible lines, optional invisible (render mode 3) lines."""
    canvas = Canvas(str(path), pagesize=size)
    canvas.setFont('Helvetica', 12)
    y = size[1] - 40
    for line in lines:
        canvas.drawString(40, y, line)
        y -= 24
    invisible = canvas.beginText(40, y)
    invisible.setFont('Helvetica', 12)
    invisible.setTextRenderMode(3)
    for line in hidden:
        invisible.textLine(line)
    canvas.drawText(invisible)
    canvas.showPage()
    canvas.save()


def attach_file(path, name, data):
    reader = PdfReader(str(path))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.add_attachment(name, data)
    writer.write(str(path))


def page_text(path, number):
    return PdfReader(str(path)).pages[number].extract_text() or ''


def packet_text(path):
    reader = PdfReader(str(path))
    return '\n'.join(page.extract_text() or '' for page in reader.pages)


def outline_targets(path):
    reader = PdfReader(str(path))
    return [(item.title, reader.get_destination_page_number(item) + 1)
            for item in reader.outline if isinstance(item, Destination)]


def reference(path, access):
    return {'stored_path': str(path), 'file_name': path.name,
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'size_bytes': path.stat().st_size, 'packet_access': access}


def make_packet(tmp_path, sources):
    packet = Packet()
    for title, access in [('Road repairs', 'public_candidate'), ('Private settlement', 'staff_only'),
                          ('Acera pública', 'public_candidate')]:
        item_id = str(uuid4())
        packet.agenda_item_ids.append(item_id)
        packet.snapshot_content.append({'id': item_id, 'meeting_id': packet.meeting_id,
                                        'title': title, 'packet_access': access})
    packet.source_references.extend(reference(path, access) for path, access in sources)
    meeting = {'title': packet.title, 'location': 'Council Chamber & Annex', 'meeting_type': 'regular',
               'scheduled_start': '2026-11-23T18:00:00-07:00'}
    return tmp_path, packet, meeting, Store(packet)


@pytest.fixture
def meeting_packet(tmp_path):
    sources = tmp_path / 'Data' / 'files' / 'meetings'
    sources.mkdir(parents=True)
    text = sources / 'maintenance.txt'
    text.write_text('Approved maintenance report', encoding='utf-8')
    private = sources / 'private-settlement.txt'
    private.write_text('Closed session settlement details', encoding='utf-8')
    pdf = sources / 'sidewalk.pdf'
    write_pdf(pdf, ['Approved sidewalk diagram'], hidden=['PRIVATE_HIDDEN_TEXT'])
    attach_file(pdf, 'secret.txt', b'SECRET ATTACHED FILE')
    return make_packet(tmp_path, [(text, 'public_candidate'), (private, 'staff_only'),
                                  (pdf, 'public_candidate')])


def test_public_packet_is_selected_ordered_immutable_and_verified(meeting_packet):
    profile, packet, meeting, store = meeting_packet
    first, _, last = packet.agenda_item_ids
    review = council_packet.preview(profile, packet, meeting, 'staff', 'public', [last, first], [2, 0])
    with pytest.raises(ValueError, match='Confirm'):
        council_packet.approve(store, profile, packet, meeting, 'staff', review['preview_id'], review['manifest_sha256'], False)
    with pytest.raises(ValueError, match='own staff session'):
        council_packet.approve(store, profile, packet, meeting, 'other', review['preview_id'], review['manifest_sha256'], True)
    result = council_packet.approve(store, profile, packet, meeting, 'staff', review['preview_id'], review['manifest_sha256'], True)
    assert council_packet.approve(store, profile, packet, meeting, 'staff', review['preview_id'], review['manifest_sha256'], True) == result
    assert len(packet.delivery_history) == 1
    manifest, path = council_packet.approved_public_packet(profile, packet, result['approval_id'])
    assert manifest['agenda_item_ids'] == [first, last]
    assert manifest['source_indexes'] == [0, 2]
    assert manifest['approved_by'] == 'staff'
    assert manifest['index'] == [['Agenda', 2], ['maintenance.txt', 3], ['sidewalk.pdf', 4]]
    html = (path / 'agenda.html').read_text(encoding='utf-8')
    assert 'City Council &lt;agenda&gt;' in html
    assert 'Acera pública' in html
    assert 'Private' not in html and 'private' not in html
    parser = AgendaOutline()
    parser.feed(html)
    assert parser.outline == ['main', 'h1', 'h2', 'ol', 'h2', 'ul', 'a']
    reader = PdfReader(str(path / 'packet.pdf'))
    assert len(reader.pages) == 4
    assert [page for _, page in outline_targets(path / 'packet.pdf')] == [2, 3, 4]
    cover = page_text(path / 'packet.pdf', 0)
    assert cover.index('City Council') < cover.index('Council Chamber') < cover.index('Agenda') < cover.index('1 / 4')
    ordered = page_text(path / 'packet.pdf', 1)
    assert ordered.index('Agenda') < ordered.index('Road repairs') < ordered.index('Acera pública') < ordered.index('2 / 4')
    assert 'Approved maintenance report' in page_text(path / 'packet.pdf', 2)
    with pdfplumber.open(path / 'packet.pdf') as pdf:
        assert pdf.pages[3].images
    assert 'PRIVATE_HIDDEN_TEXT' not in packet_text(path / 'packet.pdf')
    from base64 import b64decode
    chunk = council_packet.download_chunk(profile, packet, 'staff', result['approval_id'], result['manifest_sha256'], 'packet.pdf', 0, True)
    assert b64decode(chunk['content_base64']) == (path / 'packet.pdf').read_bytes()
    (path / 'agenda.html').write_text('changed')
    with pytest.raises(ValueError, match='reviewed hashes'):
        council_packet.approved_public_packet(profile, packet, result['approval_id'])


def test_staff_packet_keeps_attachment_text(meeting_packet):
    profile, packet, meeting, _ = meeting_packet
    review = council_packet.preview(profile, packet, meeting, 'staff', 'staff', [], [])
    text = packet_text(Path(review['folder']) / 'packet.pdf')
    assert 'Approved maintenance report' in text
    assert 'Approved sidewalk diagram' in text
    assert 'Closed session settlement details' in text


def test_public_packet_drops_hidden_text_and_attached_files(meeting_packet):
    profile, packet, meeting, _ = meeting_packet
    first = packet.agenda_item_ids[0]
    review = council_packet.preview(profile, packet, meeting, 'staff', 'public', [first], [2])
    pdf_path = Path(review['folder']) / 'packet.pdf'
    assert 'PRIVATE_HIDDEN_TEXT' not in packet_text(pdf_path)
    assert not PdfReader(str(pdf_path)).attachments
    with pdfplumber.open(pdf_path) as pdf:
        assert pdf.pages[-1].images
        assert 'PRIVATE_HIDDEN_TEXT' not in (pdf.pages[-1].extract_text() or '')


def test_rotated_page_is_turned_upright_and_shown_in_full(tmp_path):
    sources = tmp_path / 'Data' / 'files' / 'meetings'
    sources.mkdir(parents=True)
    sideways = sources / 'site-plan.pdf'
    canvas = Canvas(str(sideways), pagesize=(612, 792))
    canvas.saveState()
    canvas.translate(60, 100)
    canvas.rotate(90)
    canvas.setFont('Helvetica', 30)
    canvas.drawString(0, 0, 'SITE PLAN 90')
    canvas.restoreState()
    canvas.showPage()
    canvas.save()
    reader = PdfReader(str(sideways))
    writer = PdfWriter()
    page = reader.pages[0]
    page.rotate(90)
    writer.add_page(page)
    writer.write(str(sideways))
    profile, packet, meeting, _ = make_packet(tmp_path, [(sideways, 'public_candidate')])
    review = council_packet.preview(profile, packet, meeting, 'staff', 'staff', [], [])
    with pdfplumber.open(Path(review['folder']) / 'packet.pdf') as pdf:
        shown = pdf.pages[-1]
        chars = [char for char in shown.chars if char['text'].strip() and char['top'] < 740]
        assert ''.join(char['text'] for char in chars) == 'SITEPLAN90'
        assert all(char['upright'] for char in chars)
        assert all(0 <= char['x0'] and char['x1'] <= shown.width and
                   0 <= char['top'] and char['bottom'] <= shown.height for char in chars)


def test_cut_off_pdf_gives_clear_message(meeting_packet):
    profile, packet, meeting, _ = meeting_packet
    good = (profile / 'Data' / 'files' / 'meetings' / 'sidewalk.pdf').read_bytes()
    cut = council_packet.upload_source(profile, packet.meeting_id, 'staff', 'cut-off.pdf',
                                       good[:len(good) - 80], 8 * 1024 * 1024)
    packet.source_references.append(
        council_packet.read_upload(profile, packet.meeting_id, 'staff', cut['upload_id'], 'staff_only'))
    with pytest.raises(ValueError, match='Cannot render cut-off.pdf: the PDF is cut off or damaged'):
        council_packet.preview(profile, packet, meeting, 'staff', 'staff', [], [])


LATIN_EXTENDED_NAMES = ('Žluťoučký kůň', 'Łódź', 'Şişli', 'Ćiro', 'Řeka')


def test_latin_extended_names_survive_in_both_packets(tmp_path):
    sources = tmp_path / 'Data' / 'files' / 'meetings'
    sources.mkdir(parents=True)
    line = ', '.join(LATIN_EXTENDED_NAMES) + ' 会议'
    text = sources / 'names.txt'
    text.write_text(line, encoding='utf-8')
    profile, packet, meeting, _ = make_packet(tmp_path, [(text, 'public_candidate')])
    packet.snapshot_content[0]['title'] = line
    staff = council_packet.preview(profile, packet, meeting, 'staff', 'staff', [], [])
    staff_text = packet_text(Path(staff['folder']) / 'packet.pdf')
    for name in (*LATIN_EXTENDED_NAMES, '会议'):
        assert name in staff_text
    assert '\x00' not in staff_text
    public = council_packet.preview(profile, packet, meeting, 'staff', 'public',
                                    [packet.agenda_item_ids[0]], [0])
    public_text = packet_text(Path(public['folder']) / 'packet.pdf')
    for name in (*LATIN_EXTENDED_NAMES, '会议'):
        assert name in public_text
    assert '\x00' not in public_text


def test_closed_items_and_sources_cannot_be_promoted_in_preview(meeting_packet):
    profile, packet, meeting, _ = meeting_packet
    public, closed, _ = packet.agenda_item_ids
    with pytest.raises(ValueError, match='explicitly designated'):
        council_packet.preview(profile, packet, meeting, 'staff', 'public', [public, closed], [])
    with pytest.raises(ValueError, match='public release copies'):
        council_packet.preview(profile, packet, meeting, 'staff', 'public', [public], [1])
    meeting['meeting_type'] = 'closed_session'
    with pytest.raises(ValueError, match='closed or executive'):
        council_packet.preview(profile, packet, meeting, 'staff', 'public', [public], [0])


def test_changed_sources_newer_revision_and_damaged_document_fail_closed(meeting_packet):
    profile, packet, meeting, store = meeting_packet
    review = council_packet.preview(profile, packet, meeting, 'staff', 'staff', [], [])
    store.versions.append(replace(packet, packet_version=2))
    with pytest.raises(ValueError, match='newer packet revision'):
        council_packet.approve(store, profile, packet, meeting, 'staff', review['preview_id'], review['manifest_sha256'], False)
    store.versions.pop()
    broken = council_packet.upload_source(profile, packet.meeting_id, 'staff', 'broken.pdf', b'this is not a PDF', 1024)
    with pytest.raises(ValueError, match='selected meeting and staff account'):
        council_packet.read_upload(profile, packet.meeting_id, 'other', broken['upload_id'], 'staff_only')
    packet.source_references.append(council_packet.read_upload(profile, packet.meeting_id, 'staff', broken['upload_id'], 'staff_only'))
    with pytest.raises(ValueError, match='selected sources changed'):
        council_packet.approve(store, profile, packet, meeting, 'staff', review['preview_id'], review['manifest_sha256'], False)
    with pytest.raises(ValueError, match='Cannot render broken.pdf'):
        council_packet.preview(profile, packet, meeting, 'staff', 'staff', [], [])
    assert not packet.delivery_history
