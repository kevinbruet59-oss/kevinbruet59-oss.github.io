#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lit un calendrier iCal public (Google Agenda) et ecrit agenda.json
   avec les prochains evenements, pour le tableau de bord maison.
   Aucune cle API : le flux .ics est public."""

import os, re, json, urllib.request
from datetime import datetime, date, timedelta, timezone
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("Europe/Paris")
except Exception:
    TZ = timezone(timedelta(hours=1))

ICS_URL = os.environ.get(
    "ICS_URL",
    "https://calendar.google.com/calendar/ical/aurorevanesse%40gmail.com/public/basic.ics",
)
MAX_EVENTS = 8
HORIZON_JOURS = 60

JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
MOIS = ["janv.", "fevr.", "mars", "avr.", "mai", "juin",
        "juil.", "aout", "sept.", "oct.", "nov.", "dec."]


def charger(url):
    req = urllib.request.Request(url, headers={"User-Agent": "home-dashboard-agenda/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def deplier(texte):
    # ICS : les longues lignes sont coupees par CRLF + espace/tab
    return texte.replace("\r\n ", "").replace("\r\n\t", "").replace("\n ", "").replace("\n\t", "")


def deechap(v):
    return v.replace("\\,", ",").replace("\\;", ";").replace("\\n", " ").replace("\\N", " ").strip()


def parse_dt(prop, val):
    """Retourne (datetime_aware, all_day_bool)."""
    val = val.strip()
    if "VALUE=DATE" in prop and "DATE-TIME" not in prop:
        d = datetime.strptime(val[:8], "%Y%m%d")
        return d.replace(tzinfo=TZ), True
    if val.endswith("Z"):
        d = datetime.strptime(val[:15], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
        return d.astimezone(TZ), False
    m = re.search(r"TZID=([^:;]+)", prop)
    tz = TZ
    if m:
        try:
            tz = ZoneInfo(m.group(1))
        except Exception:
            tz = TZ
    d = datetime.strptime(val[:15], "%Y%m%dT%H%M%S")
    return d.replace(tzinfo=tz).astimezone(TZ), False


def libelle_date(d, today):
    jd = d.date()
    if jd == today:
        return "Aujourd'hui"
    if jd == today + timedelta(days=1):
        return "Demain"
    return "%s %d %s" % (JOURS[d.weekday()], d.day, MOIS[d.month - 1])


def main():
    try:
        brut = deplier(charger(ICS_URL))
    except Exception as e:
        # En cas d'echec reseau, on n'ecrase pas un agenda existant
        print("Echec telechargement:", e)
        raise SystemExit(0)

    now = datetime.now(TZ)
    today = now.date()
    limite = now + timedelta(days=HORIZON_JOURS)
    events = []

    for bloc in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", brut, re.S):
        props = {}
        for ligne in bloc.strip().splitlines():
            if ":" not in ligne:
                continue
            cle, val = ligne.split(":", 1)
            props[cle.split(";")[0]] = (cle, val)
        if "DTSTART" not in props:
            continue
        pcle, pval = props["DTSTART"]
        try:
            start, allday = parse_dt(pcle, pval)
        except Exception:
            continue
        # on garde ce qui n'est pas termine et dans l'horizon
        if start.date() < today or start > limite:
            # pour un evenement en cours aujourd'hui on garde quand meme si c'est aujourd'hui
            if start.date() != today:
                continue
        titre = deechap(props["SUMMARY"][1]) if "SUMMARY" in props else "Occupe"
        events.append({
            "title": titre,
            "start": start.isoformat(),
            "allday": allday,
            "dateLabel": libelle_date(start, today),
            "timeLabel": "Journee" if allday else start.strftime("%H:%M"),
        })

    events.sort(key=lambda e: e["start"])
    events = events[:MAX_EVENTS]

    out = {"updated": now.isoformat(), "count": len(events), "events": events}
    with open("agenda.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=True, indent=1)
    print("agenda.json ecrit :", len(events), "evenements")


if __name__ == "__main__":
    main()
