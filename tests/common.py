"""Shared helpers. The Treasury's files and the model's answers are mocked: no network and no Studio.

files/ has real entries: change files shortened to some of their entries, and 409 entries of the whole list of 18 December 2026
with the count in its head changed to 409. Everything else in them is as the Treasury printed it."""
import re
import types
from html import escape
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = str(ROOT / "contracts" / "cyber_sanctions_check.py")
FILES = ROOT / "tests" / "files"
REAL = (FILES / "sdn-excerpt.xml").read_text(encoding="utf-8")
SAME = "They are the same.\nFITS: the address\nANSWER: SAME"
DIFFERENT = "Two parties.\nFITS: NOTHING\nANSWER: DIFFERENT"


def change(publication):
    return (FILES / f"change-{publication}-excerpt.xml").read_text(encoding="utf-8")


def engine():
    src = Path(CONTRACT).read_text()
    ns = {}
    exec(compile(src[src.index("# ==== engine: begin"):src.index("# ==== engine: end")], "engine", "exec"), ns)
    return types.SimpleNamespace(**ns)


@pytest.fixture(scope="session")
def E():
    return engine()


class Party:
    """An invented party, as an entry of the whole list and as an entry of a change file."""

    def __init__(self, number="70001", name="ORBITAL QUARTZ TRADING", first="", kind="Entity", aka=(), born=(), papers=(), rows=(), programs=("CYBER2",), city="Oslo", country="Norway"):
        self.number, self.name, self.first, self.kind, self.aka, self.born, self.papers, self.rows, self.programs, self.city, self.country = (
            number, name, first, kind, aka, born, papers, rows, programs, city, country)

    def but(self, **new):
        return Party(**{**self.__dict__, **new})

    def listed(self):
        t = lambda tag, text: f"<{tag}>{escape(text, quote=False)}</{tag}>\n" if text else ""
        aka = "".join(f"<aka>\n<uid>1</uid>\n<type>a.k.a.</type>\n<category>strong</category>\n{t('lastName', x)}</aka>\n" for x in self.aka)
        ids = "".join(f"<id>\n<uid>1</uid>\n{t('idType', k)}{t('idNumber', n)}{t('idCountry', c)}</id>\n" for k, n, c in tuple(self.papers) + tuple(self.rows))
        born = "".join(f"<dateOfBirthItem>\n<uid>1</uid>\n{t('dateOfBirth', x)}<mainEntry>true</mainEntry>\n</dateOfBirthItem>\n" for x in self.born)
        return (f"<sdnEntry>\n<uid>{self.number}</uid>\n{t('firstName', self.first)}{t('lastName', self.name)}{t('sdnType', self.kind)}<programList>\n" + "".join(t("program", p) for p in self.programs) +
                "</programList>\n" + (f"<idList>\n{ids}</idList>\n" if ids else "") + (f"<akaList>\n{aka}</akaList>\n" if aka else "") +
                f"<addressList>\n<address>\n<uid>1</uid>\n{t('city', self.city)}{t('country', self.country)}</address>\n</addressList>\n" + (f"<dateOfBirthList>\n{born}</dateOfBirthList>\n" if born else "") + "</sdnEntry>\n")

    def removed(self, action=' action="remove"', lists=("SDN List",)):
        x = lambda text: escape(text, quote=False)
        name = lambda text, first, main: (f'<name id="1">\n<isPrimary>{main}</isPrimary>\n<translations>\n<translation id="1">\n<isPrimary>true</isPrimary>\n<script refId="1">Latin</script>\n' +
                                          (f"<formattedFirstName>{x(first)}</formattedFirstName>\n" if first else "") + f"<formattedLastName>{x(text)}</formattedLastName>\n</translation>\n</translations>\n</name>\n")
        rows = [("Birthdate", b, "") for b in self.born] + list(self.rows)
        return (f'<entity id="{self.number}"{action}>\n<generalInfo>\n<identityId>1</identityId>\n<entityType refId="1">{self.kind}</entityType>\n</generalInfo>\n<sanctionsLists>\n' +
                "".join(f'<sanctionsList id="1" refId="1">{x(s)}</sanctionsList>\n' for s in lists) + "</sanctionsLists>\n<sanctionsPrograms>\n" + "".join(f'<sanctionsProgram id="1">{x(p)}</sanctionsProgram>\n' for p in self.programs) +
                "</sanctionsPrograms>\n<names>\n" + name(self.name, self.first, "true") + "".join(name(a, "", "false") for a in self.aka) + '</names>\n<addresses>\n<address id="1">\n' +
                f'<country refId="1">{x(self.country)}</country>\n<translations>\n<translation id="1">\n<addressParts>\n<addressPart id="1">\n<type refId="1">CITY</type>\n<value>{x(self.city)}</value>\n</addressPart>\n</addressParts>\n'
                "</translation>\n</translations>\n</address>\n</addresses>\n<features>\n" +
                "".join(f'<feature id="1">\n<type featureTypeId="1">{x(k)}</type>\n<value>{x(v)}</value>\n</feature>\n' for k, v, _c in rows) + "</features>\n<identityDocuments>\n" +
                "".join(f'<identityDocument id="1">\n<type refId="1">{x(k)}</type>\n<documentNumber>{x(n)}</documentNumber>\n' + (f'<issuingCountry refId="1">{x(c)}</issuingCountry>\n' if c else "") + "</identityDocument>\n"
                        for k, n, c in self.papers) + "</identityDocuments>\n</entity>\n")


def the_list(*parties, date="12/23/2026", base=REAL, count=None):
    """The real excerpt with these parties added."""
    n = base.count("<sdnEntry>") + len(parties)
    text = base.replace("</sdnList>", "".join(p.listed() for p in parties) + "</sdnList>")
    text = re.sub(r"<Record_Count>\d+", f"<Record_Count>{n if count is None else count}", text)
    return re.sub(r"<Publish_Date>[^<]*", f"<Publish_Date>{date}", text)


def change_file(*entries, date="2026-12-22"):
    return ('<?xml version="1.0" encoding="utf-8" standalone="yes"?>\n<sanctionsData xmlns="https://www.treasury.gov/ofac/DeltaFile/1.0">\n<publicationInfo>\n<datePublished>' + date +
            "T00:00:00-05:00</datePublished>\n<publicationType>Standard Action</publicationType>\n</publicationInfo>\n<entities>\n" + "".join(e.removed() if isinstance(e, Party) else e for e in entries) + "</entities>\n</sanctionsData>")


ORBITAL = Party(aka=("ORBITAL QUARTZ LTD", "KVARTS ORBITA"), papers=(("Tax ID No.", "7712-345678", "Norway"),), rows=(("Website", "www.orbital-quartz.example", ""),))


def addr(a):
    return "0x" + bytes(a).hex() if not isinstance(a, str) else a


class Desk:
    """One deployed contract, a payer who opens holds, the person who decides, and a stranger who adds facts."""

    def __init__(self, vm, c, payer, person, other):
        self.vm, self.c, self.payer, self.person, self.other = vm, c, payer, person, other

    def web(self, whole=None, changes=None, publication="1130", model=None, status=200):
        self.vm.clear_mocks()
        host = r"^https://sanctionslistservice\.ofac\.treas\.gov/"
        if whole is not None:
            self.vm.mock_web(host + r"api/PublicationPreview/exports/SDN\.XML$", {"status": status, "body": whole})
        if changes is not None:
            self.vm.mock_web(host + "changes/" + str(publication) + "$", {"status": status, "body": changes})
        for part, answer in ({"": model} if isinstance(model, str) else model or {}).items():     # an answer for each question that has this text after RECORD 2
            self.vm.mock_llm(r"(?s)^You compare two records.*\nRECORD 2\n.*" + part, answer)

    def check(self, whole, number="70001", at=None):
        if at:
            self.vm.warp(at)
        self.web(whole)
        self.vm.sender = self.other
        return self.c.check(number)

    def removal(self, whole, changes, number="70001", publication="1130", at=None):
        if at:
            self.vm.warp(at)
        self.web(whole, changes, publication)
        self.vm.sender = self.other
        return self.c.read_removal(number, publication)

    def ask(self, model=DIFFERENT, number="70001", neighbours="", who=None):
        self.web(model=model)
        self.vm.sender = who or self.other
        return self.c.ask_model(number, neighbours)

    def open(self, fact, ref="invoice 1", name="ORBITAL QUARTZ TRADING", person=None):
        self.vm.sender = self.payer
        return self.c.open_hold(fact, name, ref, addr(self.person if person is None else person))["hold_id"]

    def near(self, hold):
        return ", ".join(n["number"] for n in self.c.hold_file(hold)["neighbours"])

    def release(self, hold, neighbours=None, note="compared all of them", at=None, who=None):
        if at:
            self.vm.warp(at)
        self.vm.sender = who or self.person
        return self.c.release(hold, self.near(hold) if neighbours is None else neighbours, note)

    def keep(self, hold, who=None):
        self.vm.sender = who or self.person
        return self.c.keep(hold, "stays on hold")

    def payment(self, ref="invoice 1"):
        p = self.c.payment(addr(self.payer), ref)
        return p["answer"], p["why"]

    def missing(self, hold):
        return self.c.hold_file(hold)["missing"]


@pytest.fixture
def desk(direct_vm, direct_deploy, direct_owner, direct_alice, direct_bob):
    direct_vm.warp("2026-12-23T10:00:00.000000Z")
    direct_vm.sender = direct_owner
    return Desk(direct_vm, direct_deploy(CONTRACT), direct_owner, direct_alice, direct_bob)


def refused(call, why=""):
    with pytest.raises(Exception) as e:
        call()
    assert why in str(e.value), str(e.value)
