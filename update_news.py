import datetime
import json
import os
import re
import xml.sax.saxutils as sax
import feedparser
import urllib.parse
import requests

FLUX_RSS = {
    # 1. Pointu -> Généraliste (Numérique & Sciences)
    "Intelligence Artificielle": [
        "https://www.actuia.com/feed/",
        "https://www.numerama.com/tech/intelligence-artificielle/feed/",
        "https://www.lebigdata.fr/feed",
    ],
    "Tech": [
        "https://www.numerama.com/feed/",
        "https://www.francetvinfo.fr/internet.rss",
        "https://www.frandroid.com/feed",
        "https://www.01net.com/rss/info/flux-rss/flux-toutes-les-actualites/",
    ],
    "Sciences & Espace": [
        "https://www.futura-sciences.com/rss/actualites.xml",
        "https://www.sciencesetavenir.fr/rss.xml",
        "https://www.cite-espace.com/feed/",
    ],

    # 2. Pointu -> Généraliste (Culture, Histoire & Pop Culture)
    "Savoirs & Histoire": [
        "https://www.herodote.net/rss.php",
        "https://www.lhistoire.fr/rss.xml",
        "https://www.scienceshumaines.com/rss.xml",
        "https://www.radiofrance.fr/franceculture/rss",
    ],
    "Jeux Vidéo & Pop Culture": [
        "https://www.jeuxvideo.com/rss/rss.xml",
        "https://fr.ign.com/feed.xml",
        "https://www.gamekult.com/feed.xml",
    ],
    "Musique & Sorties": [
        "https://www.franceinfo.fr/culture/musique.rss",
        "https://www.booska-p.com/feed/",
        "https://www.lemonde.fr/musiques/rss_full.xml",
        "https://www.radiofrance.fr/fip/rss",
    ],
    "Culture": [
        "https://www.francetvinfo.fr/culture.rss",
        "https://www.lemonde.fr/culture/rss_full.xml",
        "https://www.telerama.fr/rss/une.xml",
    ],

    # 3. Sport & Économie
    "Sport": [
        "https://dwh.lequipe.fr/api/edito/rss?path=/Football",
        "https://www.basketusa.com/feed/",
        "https://www.rugbyrama.fr/rss.xml",
        "https://www.francetvinfo.fr/sports.rss",
        "https://rmcsport.bfmtv.com/rss/basket/",
        "https://rmcsport.bfmtv.com/rss/rugby/",
        "https://www.footmercato.net/flux-rss",
    ],
    "Économie": [
        "https://www.francetvinfo.fr/economie.rss",
        "https://www.lemonde.fr/economie/rss_full.xml",
        "https://www.latribune.fr/feed.xml",
        "https://www.lesechos.fr/rss/rss_une.xml",
    ],

    # 4. Pointu -> Généraliste (France, Politique & Justice)
    "Politique & Institutions": [
        "https://www.lemonde.fr/politique/rss_full.xml",
        "https://www.publicsenat.fr/feed",
        "https://www.francetvinfo.fr/politique.rss",
        "https://www.vie-publique.fr/actualites/rss.xml",
    ],
    "Justice & Société": [
        "https://www.lemonde.fr/societe/rss_full.xml",
        "https://www.francetvinfo.fr/faits-divers/justice-proces.rss",
        "https://www.liberation.fr/arc/outboundfeeds/rss-all/category/societe/?outputType=xml",
        "https://www.dalloz-actualite.fr/rss.xml",
    ],
    "France": [
        "https://www.francetvinfo.fr/france.rss",
        "https://www.lefigaro.fr/rss/figaro_actualites.xml",
        "https://www.20minutes.fr/feeds/rss-france.xml",
    ],

    # 5. Pointu -> Généraliste (International)
    "Géopolitique & Défense": [
        "https://www.opex360.com/feed/",
        "https://www.courrierinternational.com/feed/all/rss.xml",
        "https://www.iris-france.org/feed/",
        "https://www.lemonde.fr/geopolitique/rss_full.xml",
    ],
    "Monde": [
        "https://www.francetvinfo.fr/monde.rss",
        "https://www.lemonde.fr/international/rss_full.xml",
        "https://www.rfi.fr/fr/monde/rss",
        "https://www.france24.com/fr/rss",
    ],
}

SECTIONS_META = [
    {"id": "monde", "label": "Monde", "icon": "🌍", "cls": "intl"},
    {"id": "geopolitique", "label": "Géopolitique & Défense", "icon": "🌐", "cls": "agenda"},
    {"id": "france", "label": "France", "icon": "🇫🇷", "cls": "pol"},
    {"id": "economie", "label": "Économie", "icon": "💶", "cls": "fin"},
    {"id": "sport", "label": "Sport", "icon": "⚽", "cls": "foot"},
    {"id": "politique", "label": "Politique & Institutions", "icon": "🏛️", "cls": "pol"},
    {"id": "justice", "label": "Justice & Société", "icon": "⚖️", "cls": "soc"},
    {"id": "tech", "label": "Tech", "icon": "💻", "cls": "tech"},
    {"id": "ia", "label": "Intelligence Artificielle", "icon": "🤖", "cls": "tech"},
    {"id": "sciences", "label": "Sciences & Espace", "icon": "🚀", "cls": "sci"},
    {"id": "jv", "label": "Jeux Vidéo & Pop Culture", "icon": "🎮", "cls": "cult"},
    {"id": "musique", "label": "Musique & Sorties", "icon": "🎵", "cls": "cult"},
    {"id": "culture", "label": "Culture", "icon": "🎭", "cls": "soc"},
    {"id": "savoirs", "label": "Savoirs & Histoire", "icon": "📜", "cls": "pa"},
    {"id": "retro", "label": "Rétro", "icon": "🕰️", "cls": "soc"},
]

LABEL_TO_ID = {s["label"]: s["id"] for s in SECTIONS_META}


def nettoyer_html(texte):
    propre = re.sub(r"<[^>]+>", " ", texte or "")
    return re.sub(r"\s+", " ", propre).strip()


def collecter_articles():
    bruts = {}
    headers = {"User-Agent": "Mozilla/5.0 (compatible; LeCondenseBot/1.0; +https://github.com)"}
    for rubrique, urls in FLUX_RSS.items():
        articles = []
        vus = set()
        limite_par_flux = 6 if rubrique == "Sport" else 12
        for url in urls:
            try:
                r = requests.get(url, headers=headers, timeout=10)
                flux = feedparser.parse(r.content)
                source = nettoyer_html(flux.feed.get("title", "")) or url.split("/")[2]
                for entry in flux.entries[:limite_par_flux]:
                    titre = nettoyer_html(entry.get("title", ""))
                    if not titre or titre.lower() in vus:
                        continue
                    vus.add(titre.lower())
                    resume = nettoyer_html(entry.get("summary", entry.get("description", "")))[:260]
                    articles.append({
                        "titre": titre,
                        "resume": resume,
                        "lien": entry.get("link", ""),
                        "source": source[:32],
                    })
            except Exception as err:
                print(f"⚠️ Flux ignoré ({url}) : {err}")
                continue
        print(f"📥 {rubrique} : {len(articles)} brèves collectées")
        bruts[rubrique] = articles[:(30 if rubrique == "Sport" else 20)]
    return bruts

def chercher_retro_wikipedia():
    maintenant = datetime.datetime.now(datetime.timezone.utc)
    mois = maintenant.strftime("%m")
    jour = maintenant.strftime("%d")
    url_api = f"https://fr.wikipedia.org/api/rest_v1/feed/onthisday/events/{mois}/{jour}"
    headers = {"User-Agent": "LeCondenseJournal/1.0"}

    mots_france = (
        "france", "français", "française", "paris", "roi de france", "république",
        "napoleon", "napoléon", "gaulle", "versailles", "lyon", "marseille", "louis "
    )
    mots_importants = (
        "guerre", "bataille", "traité", "révolution", "indépendance", "constitution",
        "empire", "roi", "président", "découverte", "invention", "loi", "abolition",
        "fondation", "chute", "armistice", "mort", "couronnement", "sacre", "victoire"
    )

    try:
        r = requests.get(url_api, headers=headers, timeout=10)
        if r.status_code == 200:
            events = r.json().get("events", [])
            avant_1970 = [e for e in events if e.get("year", 9999) < 1970]

            # Classement par importance historique (France en priorité + événement majeur)
            candidats = []
            for e in avant_1970:
                texte = e.get("text", "")
                texte_min = texte.lower()
                pages = e.get("pages", [])
                if not pages:
                    continue

                score = 0
                if any(m in texte_min for m in mots_france):
                    score += 5
                score += sum(2 for m in mots_importants if m in texte_min)
                candidats.append((score, e))

            candidats.sort(key=lambda x: x[0], reverse=True)
            choix = candidats[0][1] if candidats else (avant_1970[0] if avant_1970 else None)

            if choix:
                annee = str(choix.get("year"))
                texte = choix.get("text", "").strip()
                pages = choix.get("pages", [])

                # On prend la vraie page du sujet (en évitant les pages qui sont juste l'année ou le jour)
                page_cible = next(
                    (p for p in pages if not p.get("title", "").isdigit() and "_" not in p.get("title", "")[:2]),
                    pages[0] if pages else None
                )

                titre_page = page_cible.get("normalizedtitle", f"Événement de {annee}") if page_cible else f"Événement de {annee}"
                lien_base = page_cible.get("content_urls", {}).get("desktop", {}).get("page", "https://fr.wikipedia.org/wiki/Histoire_de_France") if page_cible else "https://fr.wikipedia.org/wiki/Histoire_de_France"
                extrait = page_cible.get("extract", texte) if page_cible else texte

                # Ajout du fragment #:~:text= pour scroller et surligner directement l'événement sur la page
                mots_clefs = " ".join(texte.split()[:6]).rstrip(".,;:")
                fragment = urllib.parse.quote(mots_clefs)
                lien_direct = f"{lien_base}#:~:text={fragment}"

                return [
                    ["Rétro", f"{annee} — {titre_page}", extrait, lien_direct, "Wikipédia", texte]
                ]
    except Exception:
        pass

    return [
        ["Rétro", "1889 — Inauguration de la tour Eiffel", "La tour Eiffel est inaugurée à Paris à l'occasion de l'Exposition universelle de 1889, marquant le centenaire de la Révolution française.", "https://fr.wikipedia.org/wiki/Tour_Eiffel#:~:text=Exposition%20universelle%20de%201889", "Wikipédia", "Symbole majeur de l'ingénierie et de l'histoire de France."]
    ]

def est_meme_sujet(titre1, titre2):
    """Détecte si deux titres parlent du même événement même avec une formulation différente."""
    stop_words = {
        "dans", "pour", "avec", "sans", "sous", "vers", "chez", "entre",
        "mais", "donc", "or", "ni", "car", "que", "qui", "quoi", "dont",
        "cette", "ces", "son", "ses", "leur", "leurs", "notre", "votre",
        "plus", "moins", "très", "tout", "tous", "toute", "toutes",
        "fait", "faire", "dit", "dire", "être", "avoir", "après", "avant",
        "contre", "selon", "comment", "pourquoi", "quand", "france", "paris"
    }
    
    def extraire_mots(t):
        # Garde uniquement les mots de 4 lettres et plus qui ne sont pas des mots vides
        mots = re.findall(r"[a-zàâäéèêëîïôöùûüç]{4,}", t.lower())
        return {m for m in mots if m not in stop_words}

    mots1 = extraire_mots(titre1)
    mots2 = extraire_mots(titre2)
    
    if not mots1 or not mots2:
        return False
        
    communs = mots1.intersection(mots2)
    # Si au moins 2 mots forts sont identiques (ex: "loup" + "intermarché"), c'est le même sujet
    return len(communs) >= 2

def charger_historique_editions():
    """Récupère les liens et titres complets des 2 dernières éditions."""
    liens_vus = set()
    titres_vus = []
    try:
        if os.path.exists("editions.json"):
            with open("editions.json", "r", encoding="utf-8") as f:
                data = json.load(f)
            for edition in data.get("editions", [])[:14]:
                for sid, articles in edition.get("items", {}).items():
                    if sid == "retro":
                        continue
                    for art in articles:
                        if len(art) >= 4:
                            liens_vus.add(art[3].strip().lower())
                            titres_vus.append(art[1])
    except Exception:
        pass
    return liens_vus, titres_vus

def construire_secours(bruts):
    items, summary, top = {}, {}, []
    liens_vus, titres_vus = charger_historique_editions()

    def deja_traite(article):
        lien = article["lien"].strip().lower()
        titre = article["titre"]
        if lien in liens_vus:
            return True
        if any(est_meme_sujet(titre, t_ancien) for t_ancien in titres_vus):
            return True
        return False

    for rub, arts in bruts.items():
        sid = LABEL_TO_ID.get(rub, rub.lower())
        selection = []

        if rub == "Sport":
            # 1. D'abord max 3 articles de Foot (priorité n°1)
            foot_sources = ("l'équipe", "foot mercato")
            for a in arts:
                if deja_traite(a):
                    continue
                is_foot = any(s in a["source"].lower() for s in foot_sources) and not any(
                    k in a["titre"].lower() for k in ("basket", "nba", "rugby", "top 14", "xv de france")
                )
                if is_foot and len(selection) < 3:
                    liens_vus.add(a["lien"].strip().lower())
                    titres_vus.append(a["titre"])
                    selection.append([rub, a["titre"], a["resume"] or a["titre"], a["lien"], a["source"], ""])

        # 2. Complète jusqu'à 6 articles pour chaque rubrique
        for a in arts:
            if len(selection) >= 6:
                break
            if deja_traite(a):
                continue
            if rub == "Sport":
                is_foot_extra = "foot" in a["source"].lower() or "foot" in a["lien"].lower()
                if is_foot_extra:
                    continue
            liens_vus.add(a["lien"].strip().lower())
            titres_vus.append(a["titre"])
            selection.append([rub, a["titre"], a["resume"] or a["titre"], a["lien"], a["source"], ""])

        # 3. Filet de sécurité si une rubrique manque d'articles neufs
        if len(selection) < 6:
            for a in arts:
                if len(selection) >= 6:
                    break
                if not any(x[3] == a["lien"] for x in selection):
                    selection.append([rub, a["titre"], a["resume"] or a["titre"], a["lien"], a["source"], ""])

        items[sid] = selection
        summary[sid] = f"{len(items[sid])} actualités sélectionnées."
        if selection and len(top) < 3:
            top.append([sid, selection[0][1]])

    items["retro"] = chercher_retro_wikipedia()
    summary["retro"] = "Éphéméride historique."

    return {
        "une": "L'essentiel de l'actualité du jour",
        "tonalite": "📡 Mode secours",
        "citation": {},
        "a_surveiller": {},
        "concept": {
            "terme": "Flux RSS",
            "domaine": "Tech",
            "definition": "Format de syndication permettant de récupérer automatiquement les titres et résumés publiés par les médias en temps réel."
        },
        "top": top,
        "figures": [
            {"l": "Flux vérifiés", "v": str(sum(len(v) for v in bruts.values())), "c": "intl"},
            {"l": "Rubriques", "v": "10", "c": "tech"},
            {"l": "Synthèse IA", "v": "Secours", "c": "fin"},
        ],
        "summary": summary,
        "items": items,
    }
    
def generer_avec_ia(bruts, date_str):
    token = os.environ.get("GEMINI_API_KEY")
    if not token:
        print("⚠️ Aucun GEMINI_API_KEY trouvé -> bascule en mode RSS de secours.")
        return construire_secours(bruts)

    liens_vus, titres_vus = charger_historique_editions()
    bruts_filtres = {}
    for rub, arts in bruts.items():
        frais = []
        for a in arts:
            lien = a["lien"].strip().lower()
            titre = a["titre"]
            if lien in liens_vus or any(est_meme_sujet(titre, t) for t in titres_vus):
                continue
            liens_vus.add(lien)
            titres_vus.append(titre)
            frais.append(a)
        bruts_filtres[rub] = frais if len(frais) >= 6 else (frais + [a for a in arts if a not in frais])

    if "Sport" in bruts_filtres:
        mots_foot = ("foot", "ligue 1", "ligue 2", "psg", "om", "ol", "real madrid", "barça", "barcelone", "premier league", "champions league", "mercato", "ballon d'or", "mbappé", "bleus")
        mots_basket = ("basket", "nba", "euroligue", "euroleague", "betclic élite", "wembanyama", "lebron", "curry", "lakers", "celtics")
        mots_rugby = ("rugby", "top 14", "pro d2", "xv de france", "six nations", "champions cup", "dupont", "stade toulousain", "racing 92", "ubb")

        foot_arts, basket_arts, rugby_arts, autres_arts = [], [], [], []
        for a in bruts_filtres["Sport"]:
            txt = (a["titre"] + " " + a["source"] + " " + a["lien"]).lower()
            if any(m in txt for m in mots_basket):
                basket_arts.append(a)
            elif any(m in txt for m in mots_rugby):
                rugby_arts.append(a)
            elif any(m in txt for m in mots_foot):
                foot_arts.append(a)
            else:
                autres_arts.append(a)

        selection_sport = foot_arts[:3] + basket_arts[:1] + rugby_arts[:1] + autres_arts[:1]
        if len(selection_sport) < 6:
            reste = [a for a in (autres_arts[1:] + basket_arts[1:] + rugby_arts[1:] + foot_arts[3:]) if a not in selection_sport]
            selection_sport += reste[: 6 - len(selection_sport)]

        bruts_filtres["Sport"] = selection_sport

    condense = {
        rub: [
            {"t": a["titre"], "r": a["resume"][:80], "u": a["lien"], "s": a["source"]}
            for a in arts[:6]
        ]
        for rub, arts in bruts_filtres.items()
    }

    prompt = (
        f"Tu es rédacteur en chef du journal quotidien 'Le Condensé' ({date_str}). "
        "STYLE ÉDITORIAL IMPÉRATIF : écriture journalistique directe, factuelle et incisive. Phrases courtes (15 à 20 mots max), voix active, chiffres et noms précis. "
        "ZÉRO LANGUE DE BOIS : bannis les formules creuses ('dans un contexte de', 'il convient de souligner', 'un enjeu majeur', 'susciter de vives réactions'). Va droit au fait.\n"
        "À partir des brèves RSS fournies, produis UNIQUEMENT un JSON valide avec les clés :\n"
        "- 'une': titre de Une percutant résumant l'actualité dominante du jour (max 12 mots, sans point final)\n"
        "- 'tonalite': qualifie l'ambiance de l'édition en 2 mots max avec un emoji (ex: '⚡ Chargée', '🔴 Tendue', '🚀 Tournant tech', '🌿 Calme')\n"
        "- 'citation': objet {'texte': phrase_choc_prononcee_dans_l_actu_du_jour, 'auteur': nom_et_fonction, 'contexte': sujet_en_5_mots}\n"
        "- 'a_surveiller': objet {'titre': signal_faible_ou_etude_ou_projet_de_loi_discret_mais_important, 'detail': pourquoi_ca_comptera_dans_6_mois_en_2_phrases}\n"
        "- 'concept': objet {'terme': mot_ou_concept_economique_geopolitique_ou_tech_du_jour, 'domaine': 'Économie'|'Géopolitique'|'Tech'|'Sciences', 'definition': explication_claire_en_2_phrases_reliee_a_l_actu_du_jour}\n"
        "- 'top': liste de 3 éléments [id_section, phrase_accroche]\n"
        "- 'figures': liste de 3 objets {'l': label_court, 'v': valeur_choc, 'c': 'fin'|'intl'|'tech'}\n"
        "- 'summary': dict {id_section: resume_en_1_ligne}\n"
        "Génère EXACTEMENT 6 éléments par rubrique d'actualité (en gardant tous les sujets fournis pour 'sport' : foot, basket, rugby et autre sport). "
        "- 'items': dict {id_section: [[tag, titre_clair, resume_2_phrases, url, source, pourquoi_ca_compte], ...]}. "
        "Si un sujet apparaît dans plusieurs sources, commence son tag par '🔥 Sujet majeur • '.\n"
        "RÈGLE ANTI-DOUBLON STRICTE : chaque sujet ne doit apparaître qu'UNE SEULE FOIS dans toute l'édition.\n"
        f"IDs valides : {list(LABEL_TO_ID.values())}.\n"
        f"Données : {json.dumps(condense, ensure_ascii=False)}"
    )

    rep = None
    try:
        rep = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json={
                "model": "gemini-3.5-flash-lite",
                "messages": [
                    {"role": "system", "content": "Tu réponds uniquement avec un objet JSON valide, sans texte ni balise markdown autour."},
                    {"role": "user", "content": prompt}
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.4,
            },
            timeout=100,
        )
        rep.raise_for_status()
        contenu = rep.json()["choices"][0]["message"]["content"].strip()

        if contenu.startswith("```"):
            contenu = re.sub(r"^```(?:json)?\s*|\s*```$", "", contenu, flags=re.DOTALL).strip()

        data = json.loads(contenu)

        if "items" in data:
            data["items"]["retro"] = chercher_retro_wikipedia()
        if "summary" in data:
            data["summary"]["retro"] = "Éphéméride historique."

        data.setdefault("tonalite", "📰 Actu du jour")
        if not isinstance(data.get("citation"), dict):
            data["citation"] = {}
        if not isinstance(data.get("a_surveiller"), dict):
            data["a_surveiller"] = {}

        print("✅ Édition générée avec succès par l'IA (Gemini) !")

        data.setdefault("une", f"L'essentiel de l'actualité du {date_str}")
        if not isinstance(data.get("concept"), dict):
            data["concept"] = {
                "terme": "Veille stratégique",
                "domaine": "Actualité",
                "definition": "Sélection quotidienne des faits marquants vérifiés à travers les principales rédactions."
            }
        return data

    except Exception as e:
        print(f"⚠️ ERREUR IA : {e}")
        if rep is not None:
            print(f"STATUT : {rep.status_code} | BRUT : {repr(rep.text[:400])}")
        return construire_secours(bruts)
        
def generer_bilan_hebdo(editions, date_id, date_label):
    semaine = editions[-7:]
    if not semaine:
        return None
    top_semaine = []
    items_hebdo = {s["id"]: [] for s in SECTIONS_META}
    for ed in semaine:
        for t in ed.get("top", [])[:1]:
            if len(top_semaine) < 5:
                top_semaine.append(t)
        for sid, arts in ed.get("items", {}).items():
            if sid in items_hebdo and arts:
                art = list(arts[0])
                art[0] = f"📅 {ed.get('id', '')} • {art[0]}"
                items_hebdo[sid].append(art)
    return {
        "id": f"{date_id}-hebdo",
        "date": f"Bilan de la semaine — {date_label}",
        "figures": [
            {"l": "Période", "v": f"{len(semaine)} jours", "c": "intl"},
            {"l": "Temps fort", "v": "Top 5", "c": "fin"},
            {"l": "Format", "v": "Hebdo", "c": "tech"},
        ],
        "top": top_semaine,
        "summary": {k: f"{len(v)} faits marquants de la semaine." for k, v in items_hebdo.items() if v},
        "items": {k: v[:5] for k, v in items_hebdo.items() if v},
        "footer": "Compilation hebdomadaire automatique générée le dimanche.",
    }


def ecrire_feed_rss(editions):
    lignes = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0"><channel>',
        "<title>L’Essentiel</title>",
        "<link>https://github.com</link>",
        "<description>L'essentiel de l'actualité quotidienne</description>",
        "<language>fr</language>",
    ]
    for ed in reversed(editions[-5:]):
        for sid, arts in ed.get("items", {}).items():
            for a in arts[:2]:
                titre_txt = " ".join(str(x) for x in a[1]) if isinstance(a[1], list) else str(a[1])
                resume_txt = " ".join(str(x) for x in a[2]) if isinstance(a[2], list) else str(a[2])
                url_txt = str(a[3][0]) if isinstance(a[3], list) else str(a[3])

                titre = sax.escape(f"[{ed.get('id', '')}] {titre_txt}")
                desc = sax.escape(resume_txt)
                lien = sax.escape(url_txt if url_txt.startswith("http") else "https://github.com")
                lignes.append(f"<item><title>{titre}</title><description>{desc}</description><link>{lien}</link></item>")
    lignes.append("</channel></rss>")
    with open("feed.xml", "w", encoding="utf-8") as f:
        f.write("\n".join(lignes))


def main():
    maintenant = datetime.datetime.now(datetime.timezone.utc)
    hier = maintenant - datetime.timedelta(days=1)
    date_id = maintenant.strftime("%Y-%m-%d")
    date_label = maintenant.strftime("Édition du %d/%m/%Y")

    bruts = collecter_articles()
    synthese = generer_avec_ia(bruts, date_label)

    nouvelle_edition = {
        "id": date_id,
        "date": date_label,
        "une": synthese.get("une", ""),
        "tonalite": synthese.get("tonalite", ""),
        "concept": synthese.get("concept", {}),
        "citation": synthese.get("citation", {}),
        "a_surveiller": synthese.get("a_surveiller", {}),
        "figures": synthese.get("figures", []),
        "top": synthese.get("top", []),
        "summary": synthese.get("summary", {}),
        "items": synthese.get("items", {}),
        "footer": f"Généré automatiquement le {maintenant.strftime('%d/%m/%Y à %H:%M UTC')}.",
    }

    if os.path.exists("editions.json"):
        with open("editions.json", "r", encoding="utf-8") as f:
            contenu = json.load(f)
    else:
        contenu = {"sections": SECTIONS_META, "editions": []}

    contenu["sections"] = SECTIONS_META
    editions = [e for e in contenu.get("editions", []) if e.get("id") != date_id]
    editions.append(nouvelle_edition)

    if maintenant.weekday() == 6:
        hebdo_id = f"{date_id}-hebdo"
        editions = [e for e in editions if e.get("id") != hebdo_id]
        bilan = generer_bilan_hebdo(editions, date_id, date_label)
        if bilan:
            editions.append(bilan)

    contenu["editions"] = editions[-365:]
    with open("editions.json", "w", encoding="utf-8") as f:
        json.dump(contenu, f, ensure_ascii=False, indent=2)

    ecrire_feed_rss(contenu["editions"])
    print(f"Édition {date_id} enregistrée ({len(contenu['editions'])} éditions en archive).")


if __name__ == "__main__":
    main()
