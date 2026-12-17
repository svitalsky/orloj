"""Czech inscriptions from the 1866 Mánes plate, in dial order.
Sources: https://www.orloj.eu/download/Desky_1866_1946+tabulka.pdf
https://www.orloj.eu/cs/simulator_kalendaria.htm
30 August is incomplete in the transcription.
"""

from model import index

ENTRIES = (
    "Nový rok",  # 01.01.
    "Ochtáb s.Štěpána",  # 02.01.
    "Ochtáb s.Jana ev.",  # 03.01.
    "Ochtáb mláďátek",  # 04.01.
    "Simeona papeže",  # 05.01.
    "Tří králův",  # 06.01.
    "Juliána muč.",  # 07.01.
    "Erharta bisk.",  # 08.01.
    "Pamucia",  # 09.01.
    "Pavla poust.",  # 10.01.
    "Higinia pap.",  # 11.01.
    "Hilama bisk.",  # 12.01.
    "Ochtáb tří králů",  # 13.01.
    "Šťastného kněze",  # 14.01.
    "Maura opata",  # 15.01.
    "Marcella mučed",  # 16.01.
    "Antonia opata",  # 17.01.
    "Prišky panny",  # 18.01.
    "Marty panny",  # 19.01.
    "Fabiána a Sebast.",  # 20.01.
    "Anežky panny",  # 21.01.
    "Vincencia mučedl.",  # 22.01.
    "Zasnoub. p.Marie",  # 23.01.
    "Timothea bisk.",  # 24.01.
    "Obrácení s.Pavla",  # 25.01.
    "Polykarpa bisk.",  # 26.01.
    "Jana Zlatoústého",  # 27.01.
    "Karla Velikého",  # 28.01.
    "Ottilie panny",  # 29.01.
    "Adelgundy panny",  # 30.01.
    "Virgilia bisk.",  # 31.01.
    "Brigidy panny",  # 01.02.
    "Den hromnic",  # 02.02.
    "Blažeje bisk.",  # 03.02.
    "Veroniky um.",  # 04.02.
    "Háty panny",  # 05.02.
    "Doroty panny",  # 06.02.
    "Romualda",  # 07.02.
    "Luciána Cyr. m.",  # 08.02.
    "Apollony panny",  # 09.02.
    "Skolastiky panny",  # 10.02.
    "Eufroziny panny",  # 11.02.
    "Eulálie panny",  # 12.02.
    "Ocht. s Doroty",  # 13.02.
    "Valentina muč.",  # 14.02.
    "Faustina muč.",  # 15.02.
    "Juliány panny",  # 16.02.
    "Politronia",  # 17.02.
    "Konkordie",  # 18.02.
    "Gabina muč.",  # 19.02.
    "Korony panny",  # 20.02.
    "Faustina",  # 21.02.
    "Stolov. s. Petra",  # 22.02.
    "Celsa bisk.",  # 23.02.
    "Matěje apost.",  # 24.02.
    "Valburgy panny",  # 25.02.
    "Nestora bisk.",  # 26.02.
    "Leandra bisk.",  # 27.02.
    "Makaria muč.",  # 28.02.
    "Albína bisk.",  # 01.03.
    "Simplicia pap.",  # 02.03.
    "Kunhuty panny",  # 03.03.
    "Přeneš. S.Václava",  # 04.03.
    "Fóky mučedl.",  # 05.03.
    "Viktora",  # 06.03.
    "Tomaše z Aquina",  # 07.03.
    "Jana Božího",  # 08.03.
    "Cyrilla a Method.",  # 09.03.
    "Čtyřiceti mučedl.",  # 10.03.
    "Roziny panny",  # 11.03.
    "Řehoře pap.",  # 12.03.
    "Eufrazie panny",  # 13.03.
    "Zachariáše bisk.",  # 14.03.
    "Longina muč.",  # 15.03.
    "Cyriaka mučedl.",  # 16.03.
    "Kedruty panny",  # 17.03.
    "Anzelma bisk.",  # 18.03.
    "Josefa pěstouna",  # 19.03.
    "Joachima vyznav.",  # 20.03.
    "Benedikta opata",  # 21.03.
    "Natanaele",  # 22.03.
    "Jetřicha",  # 23.03.
    "Gabriela archand.",  # 24.03.
    "Zvěst. p. Marie",  # 25.03.
    "Hastala mučedl.",  # 26.03.
    "Ruperta bisk.",  # 27.03.
    "Pigmenta",  # 28.03.
    "Eustachia poust.",  # 29.03.
    "Knirína muč.",  # 30.03.
    "Kvidona pap.",  # 31.03.
    "Theodory panny",  # 01.04.
    "Františka z Pauly",  # 02.04.
    "Abrahama",  # 03.04.
    "Ambrože bisk.",  # 04.04.
    "Vincencia",  # 05.04.
    "Celestína pap.",  # 06.04.
    "Marianny panny",  # 07.04.
    "Albrechta biskupa",  # 08.04.
    "Marie Egypt.",  # 09.04.
    "Ezechiela proroka",  # 10.04.
    "Lva papeže",  # 11.04.
    "Julia papeže",  # 12.04.
    "Eufemie panny",  # 13.04.
    "Tiburc. a Valer.",  # 14.04.
    "Heleny vdovy",  # 15.04.
    "Onezima muč.",  # 16.04.
    "Rudolfa An. pap.",  # 17.04.
    "Aniecta muč.",  # 18.04.
    "Hermogena",  # 19.04.
    "Sulpicia muč.",  # 20.04.
    "Anselma bisk.",  # 21.04.
    "Genesia muč.",  # 22.04.
    "Jiřího ryt.",  # 23.04.
    "Vojtěcha bisk.",  # 24.04.
    "Marka evang.",  # 25.04.
    "Anakléta",  # 26.04.
    "Anastazia pap.",  # 27.04.
    "Vitalise muč.",  # 28.04.
    "Tita muč.",  # 29.04.
    "Marka pap.",  # 30.04.
    "Filipa a Jakuba",  # 01.05.
    "Zikmunda krale",  # 02.05.
    "Nalezení s. kříže",  # 03.05.
    "Gotharta bisk.",  # 04.05.
    "Floriána",  # 05.05.
    "S. Jana v oleji",  # 06.05.
    "Domicilly panny",  # 07.05.
    "Stanislava bisk.",  # 08.05.
    "Řehoře Naz.",  # 09.05.
    "Gordiána a Epimandra",  # 10.05.
    "Mamerta muč.",  # 11.05.
    "Pankracia muč.",  # 12.05.
    "Servacia vyzn.",  # 13.05.
    "Epifania",  # 14.05.
    "Žofie panny",  # 15.05.
    "Peregrina",  # 16.05.
    "Torpeta muč.",  # 17.05.
    "Dioskora",  # 18.05.
    "Podenciany panny",  # 19.05.
    "Bernhardina muč.",  # 20.05.
    "Valeria",  # 21.05.
    "Heleny královny",  # 22.05.
    "Desideria bisk.",  # 23.05.
    "Elebora",  # 24.05.
    "Urbana papeže",  # 25.05.
    "Elentera muč.",  # 26.05.
    "Bidy kněze",  # 27.05.
    "Viléma knížete",  # 28.05.
    "Přenešení s.Prokopa",  # 29.05.
    "Viganda",  # 30.05.
    "Petronilly panny",  # 31.05.
    "Nikodema muč.",  # 01.06.
    "Marcella pap.",  # 02.06.
    "Erazima bisk.",  # 03.06.
    "Moniky",  # 04.06.
    "Bonifacia bisk.",  # 05.06.
    "Benigny kn.",  # 06.06.
    "Luciana",  # 07.06.
    "Medarda bisk.",  # 08.06.
    "Prima a Feliciána",  # 09.06.
    "Olivy panny",  # 10.06.
    "Barnabáše apost.",  # 11.06.
    "Basilida Eirina",  # 12.06.
    "Antonína Pad.",  # 13.06.
    "Basilia Vel.",  # 14.06.
    "Víta mučed",  # 15.06.
    "Diogena",  # 16.06.
    "Pauly panny",  # 17.06.
    "Marka a Marcell.",  # 18.06.
    "Protasia a Geroasia",  # 19.06.
    "Silveria pap.",  # 20.06.
    "Albana muč.",  # 21.06.
    "Deset tisíc rytířův",  # 22.06.
    "Johanny",  # 23.06.
    "Jana Křtitele",  # 24.06.
    "Elogia zlat.",  # 25.06.
    "Jana Burjana",  # 26.06.
    "Sedmi spáčův",  # 27.06.
    "Lva papeže",  # 28.06.
    "Petra a Pavla apošt.",  # 29.06.
    "Památka s.Pavla",  # 30.06.
    "Ocht. S.Jana Křtitele",  # 01.07.
    "Navštívení p.Marie",  # 02.07.
    "Přenešení s.Tomáše",  # 03.07.
    "Prokopa opata",  # 04.07.
    "Voldřicha",  # 05.07.
    "M. Jana Husi",  # 06.07.
    "Vilibalda bisk.",  # 07.07.
    "Kiliána muč.",  # 08.07.
    "Zenona",  # 09.07.
    "Sedmi Bratří",  # 10.07.
    "Přeneš. s.Benedikta",  # 11.07.
    "Hermogena",  # 12.07.
    "Markety panny",  # 13.07.
    "Bonaventury",  # 14.07.
    "Rozeslání apoštolův",  # 15.07.
    "Fausta muč.",  # 16.07.
    "Aleria vyznav.",  # 17.07.
    "Arnolda bisk.",  # 18.07.
    "Rufiny panny",  # 19.07.
    "Eliáše proroka",  # 20.07.
    "Proxedy panny",  # 21.07.
    "Máří Magdaleny",  # 22.07.
    "Apolináře mučedl.",  # 23.07.
    "Kristiny panny",  # 24.07.
    "Jakuba apoštola",  # 25.07.
    "Anny vdovy",  # 26.07.
    "Ladislava",  # 27.07.
    "Pantaleona mučedl.",  # 28.07.
    "Marty panny",  # 29.07.
    "Abdona mučedl.",  # 30.07.
    "Jeremiáše proroka",  # 31.07.
    "Petra v okovách",  # 01.08.
    "Štěpána pap.",  # 02.08.
    "Nalez. s.Štěpána",  # 03.08.
    "Justiny panny",  # 04.08.
    "P. Marie Sněžné",  # 05.08.
    "Proměn. Krista P.",  # 06.08.
    "Donata bisk.",  # 07.08.
    "Cyrialla s tovar.",  # 08.08.
    "Romana muč.",  # 09.08.
    "Vavřince muč.",  # 10.08.
    "Zuzany panny",  # 11.08.
    "Kláry panny",  # 12.08.
    "Hippolyta muč.",  # 13.08.
    "Eusebia",  # 14.08.
    "Nanebevzetí p.Marie",  # 15.08.
    "Rocha vyzn.",  # 16.08.
    "Veroniky",  # 17.08.
    "Agapita muč.",  # 18.08.
    "Vratislava",  # 19.08.
    "Štěpána krále",  # 20.08.
    "Anastasia vyzn.",  # 21.08.
    "Timot.a Symtec.",  # 22.08.
    "Filippa bisk.",  # 23.08.
    "Bartoloměje apošt.",  # 24.08.
    "Ludvíka krále",  # 25.08.
    "Zefirina pap.",  # 26.08.
    "Rufa mučedl.",  # 27.08.
    "Augustina bisk.",  # 28.08.
    "Stětí s.Jana",  # 29.08.
    "Šťastného a …",  # 30.08.
    "Paulina vyzn.",  # 31.08.
    "Jiljího opata",  # 01.09.
    "Daniela proroka",  # 02.09.
    "Magna",  # 03.09.
    "Lazara",  # 04.09.
    "Viktorina muč.",  # 05.09.
    "Zachariáše pror.",  # 06.09.
    "Reginy panny",  # 07.09.
    "Naroz. p.Marie",  # 08.09.
    "Gorgonia muč.",  # 09.09.
    "Posv. kaply s.Václava",  # 10.09.
    "Prota a Jacinta",  # 11.09.
    "Tobiáše",  # 12.09.
    "Materna bisk.",  # 13.09.
    "Povýšení s.Kříže",  # 14.09.
    "Nikodéma",  # 15.09.
    "Lidmily mučedl.",  # 16.09.
    "Lamperta bisk.",  # 17.09.
    "Methodia",  # 18.09.
    "Pelagia vyzn.",  # 19.09.
    "Eustachia muč.",  # 20.09.
    "Matouše apošt.",  # 21.09.
    "Mauricia s tov.",  # 22.09.
    "Tekly panny",  # 23.09.
    "Početí s.Jana",  # 24.09.
    "Kleofáše",  # 25.09.
    "Cypriána muč.",  # 26.09.
    "Kosmy a Damiána",  # 27.09.
    "S.Václava muč.",  # 28.09.
    "Michala archang.",  # 29.09.
    "Jeronyma uč.",  # 30.09.
    "Remigia vyzn.",  # 01.10.
    "Leodegaria bisk.",  # 02.10.
    "Gaudentia",  # 03.10.
    "Frantiska vyzn.",  # 04.10.
    "Placida muč.",  # 05.10.
    "Fidy panny",  # 06.10.
    "Marka vyzn.",  # 07.10.
    "Demetria muč.",  # 08.10.
    "Diviše s tovar.",  # 09.10.
    "Gerevna a Viktora",  # 10.10.
    "Firmiána muč.",  # 11.10.
    "Maxmiliána",  # 12.10.
    "Purkharda",  # 13.10.
    "Kalixta pap.",  # 14.10.
    "Hedviky králov.",  # 15.10.
    "Havla opata",  # 16.10.
    "Luciny",  # 17.10.
    "Lukáše evang.",  # 18.10.
    "Ptolomia a Lucia",  # 19.10.
    "Severa",  # 20.10.
    "Voršily s pannami",  # 21.10.
    "Korduly panny",  # 22.10.
    "Severina bisk.",  # 23.10.
    "Kolumbána bisk.",  # 24.10.
    "Krišpina muč.",  # 25.10.
    "Mardochea",  # 26.10.
    "Iva poust.",  # 27.10.
    "Šimona a Judy",  # 28.10.
    "Narciska bisk.",  # 29.10.
    "Volfganga bisk.",  # 30.10.
    "Hyintína muč.",  # 31.10.
    "Všech svatých",  # 01.11.
    "Dušiček",  # 02.11.
    "Eustachia",  # 03.11.
    "Jonáše pror.",  # 04.11.
    "Zachariáše a Alžběty",  # 05.11.
    "Linharta vyzn.",  # 06.11.
    "Villibroda bisk.",  # 07.11.
    "Čtyr korunovaných",  # 08.11.
    "Theodora",  # 09.11.
    "Přeneš. s.Lidmily",  # 10.11.
    "Martina bisk.",  # 11.11.
    "Pěti bratří",  # 12.11.
    "Brikcího bisk.",  # 13.11.
    "Jukunda",  # 14.11.
    "Huberta",  # 15.11.
    "Otmara opata",  # 16.11.
    "Hugona bisk.",  # 17.11.
    "Ocht. s.Mart.",  # 18.11.
    "Alžběty vdovy",  # 19.11.
    "Porciany panny",  # 20.11.
    "Obět. p.Marie",  # 21.11.
    "Cecilie panny",  # 22.11.
    "Klimenta pap.",  # 23.11.
    "Chrisogona muč.",  # 24.11.
    "Kateřiny panny",  # 25.11.
    "Lina pap.",  # 26.11.
    "Agrikola",  # 27.11.
    "Sostenesa muč.",  # 28.11.
    "Saturnina bisk.",  # 29.11.
    "Ondřeje apošt.",  # 30.11.
    "Longina ryt.",  # 01.12.
    "Bibiany muč.",  # 02.12.
    "Kasiány",  # 03.12.
    "Barbory panny",  # 04.12.
    "Sáby opata",  # 05.12.
    "Mikuláše bisk.",  # 06.12.
    "Ocht. s.Ondřeje",  # 07.12.
    "Početí pan. Marie",  # 08.12.
    "Leokadie panny",  # 09.12.
    "Abunda",  # 10.12.
    "Damazia pap.",  # 11.12.
    "Alexandra muč.",  # 12.12.
    "Lucie panny",  # 13.12.
    "Pikazia bisk.",  # 14.12.
    "Přemysla",  # 15.12.
    "Ananiaše muč.",  # 16.12.
    "Moudrosti boží",  # 17.12.
    "Lazara",  # 18.12.
    "Dionezia muč.",  # 19.12.
    "Kristiny",  # 20.12.
    "Tomáše apošt.",  # 21.12.
    "Zdenka vyz.",  # 22.12.
    "Theodosia",  # 23.12.
    "Štědrý den",  # 24.12.
    "Narození Krista P.",  # 25.12.
    "Štěpána muč.",  # 26.12.
    "Jana evang.",  # 27.12.
    "Mlaďátek",  # 28.12.
    "Tobiáše bisk.",  # 29.12.
    "Davida krále",  # 30.12.
    "Silvestra pap.",  # 31.12.
)


def entry(day):
    """Use exactly the same 365-position index as the calendar pointer."""
    return ENTRIES[index(day)]
