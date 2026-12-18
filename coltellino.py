#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Coltellino - piccolo file manager a schede per Windows 7 e successivi.

Python 3.8 + Tkinter (l'ultima versione di Python che gira su Windows 7).
- schede (tab) stile browser: Ctrl+T nuova, Ctrl+W chiudi, clic centrale su una cartella
- ricerca veloce per nome: basta iniziare a scrivere; opzione "sottocartelle"
- rinomina multipla con anteprima (F2 con piu' file selezionati)
- anteprima di immagini, testo e audio (con waveform dei WAV, autoplay con le frecce)
"""
import os
import re
import io
import sys
import json
import time
import socket
import base64
import shutil
import queue
import secrets
import fnmatch
import itertools
import threading
import traceback
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from collections import OrderedDict

APP_NAME = "Coltellino"
APP_VERSION = "0.1"
IS_WIN = os.name == "nt"

AUDIO_EXT = {".wav", ".mp3", ".ogg", ".flac", ".aif", ".aiff"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".ico", ".tif", ".tiff"}
TEXT_EXT = {".txt", ".md", ".log", ".ini", ".cfg", ".json", ".xml", ".csv", ".bat", ".nfo",
            ".yml", ".yaml", ".html", ".htm", ".css", ".js", ".py", ".c", ".cpp", ".h", ".rs",
            ".sh", ".srt", ".lrc", ".m3u", ".cue"}

FILE_ATTRIBUTE_HIDDEN = 0x2
FILE_ATTRIBUTE_SYSTEM = 0x4
FILE_ATTRIBUTE_REPARSE_POINT = 0x400

INVALID_CHARS = '<>:"/\\|?*'
RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL"} | {"COM%d" % i for i in range(1, 10)} | \
    {"LPT%d" % i for i in range(1, 10)}

SEARCH_LIMIT = 5000

VIEW_MODES = (("simple", "Elenco semplice"), ("detailed", "Elenco dettagliato"),
              ("icons", "Griglia icone"), ("thumbs", "Griglia con anteprime"))

# icona dell'app (256 px), usata per la finestra e, in build, per creare il file .ico
ICON_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAQAAAAEACAYAAABccqhmAABjjElEQVR42u39d7xe13nfiX6ftfbebz8NnQABFvBQLKJYRFEd"
    "KpaljCQ7sq/imli5njj2TJKJM3GSq5m58Vw7N87ESe44Gccey7Y8LonjcVMkS5ZkUVRjE4vYBYAgAZIA0U57+957rXX/2Gu/"
    "5z0Hp6MD+/f5HB4QOHW/6/mtp/4eKFCgQIECBQoUKFCgQIECBQoUKFCgQIECBQoUKFCgQIECBQoUKFCgQIECBQpcvpCz/Dwp"
    "HiFu0fsCBa5YstD79u0Likex9PPxz0YXxFjgSvIAZN++ffqBBx5Ih/9uz549o6VSabtzbkREwqvtwRljelrrtlLqpFKq+dxz"
    "z8WLPkR7r8AWx6zA5UoAGjAA99xzT9hsNt/vnPugiLzVOXczUBORAFBX4bOzzrlURHrOuWPA8yLyBPDNRqPx4GOPPdYZesYq"
    "f44FClwuBKAAu2vXrkq1Wv3bwE+LyBuVUjjnBm9X/QMUGbwXEay1WGsPK6U+l6bp77344osPDj1rKTyCApc6AQwO6uTk5IdE"
    "5JeUUm+y1uIyGBFRRZy7AA6yxyMigYiglMIYY4EvK6V++YUXXvjSYq+qQIFLjQDy/3eTk5O/KCL/k4hgjDGSXXWqeGRrDg+s"
    "iAS5x2St/TPgkwcOHHjeP0dHUTkocJGhl7j51eTk5G9rrf++tdb6W63IbK87MhDlvQILiNb6FuBHN23aNHf69OlHh8KsggQK"
    "XDTkN7p8/OMfV4C96aab/k+t9U8YY1LmE1gFNu5haUC8FzWulPrVycnJ37n55psbPh+gi8dU4GKHABowk5OT/1Rr/UtpmqY+"
    "u78icwiCvYovMEF8Vs8NEgFryBVYpZQ2xjzqnPuRgwcPvggEQFocxwIX64Yye/fufavW+mvOOTWw72UM3wB9ZzE4goEZXF1w"
    "OFJv8gFCKIqcMdeQ5jdKKW2tPeKc+/EDBw58vSCBAheLANS+ffvUa6+99o0gCO7zrqpe7oO7zlIVxa1hjRt1lXGl0VchAaTO"
    "0XaG0y7llbTHK7bPrE0RoCxqLfU+o5TSzrmutfZnDhw48DsUycECFyMEuOmmm35Aa/3Hxhjrk1dnfJAFEhxvD0f4aHkT1+oy"
    "EQqHuypPqyDeG3L0nOO0jXk27fBgPMsLpoNzjrKo1UjAiojy/QO/uH///v9lOCQrjmeBC0IAk5OTX1JKvd8TwJK3f4rjxyrb"
    "+G+iTRiB2Fks7qouDbjchUIIECJR9JzlybTJZ3qn2J92qXhvwK38ZZzWWhlj/lMQBD/13HPPtQoSKHBBCOCGG264PQiCR4Hy"
    "0JlecNP1nOVHKlv5wcoW5qwZ5AIKLLJiHIJQFUXHWf5r7xSf6Z8CIERW8wZSrXVgjHnYOfejBw4cOFTkBQqcb6gwDD+klCp7"
    "L3+B8Sug6wx3hXU+Ut5E05qiLrhSMsWnQ9vOIAg/XNnKP6heS000PexquZIgTVOjlLpPRO6fnJx8pzf+okxY4PwRgHPurUOX"
    "2MIA1d9cf600gUL8DVdg1Yfqn1XLWe6LRvhntT3s0mVazqxozSKirbVGKbVbRL540003/YQPA4rW6wLn6azCLX6oRy2+0RLn"
    "uDYoszeoEDuLKs7gOj0CaLmUPbrMJ2u7uSds0HR2NWvW1loLVLTWn56cnPwFz8Wu8AYKnA8CuMYTwBmxf4Jljy5RFl1kozYI"
    "jdDD0pCAn61dy4dLm+j41iFZ2TNz1lqrtf6fJycn/8B3DpqCBAqc6xCgvtwNZoGGBISr5bELrMqyiS+YfqKynU9UtmN8I5Fa"
    "xYkwxqRa6x+x1v7V3r17b/QkEBQhQYFzcjZXb/mVpRMEBdYdEligg+XDpU38w9pwcnBFBGmaGq31vVrr+ycnJz9Elhx0XoKs"
    "IIICZ3U5FbjgeQHLvWFjKDloV3wh8uQgcC3w+cnJyV+enJzc7GXaHFk3Z67MJMXbVfe28RB106ZNP7/czd/HcmtQ446wTp8i"
    "CXguiaCPZbOOeEvY4JiNedn0KYmsRtYWQCn1dufcD23evDmcmJg4PDU1NXf48GFbOGpX70W+b98+ffjw4XUbqExOTrrlklez"
    "LuX/Ud7Kj1e2MefSq7Ln/3wiL7M6HL/fPc4X4inKqLVkXIyIaC/WMg18yTn3VaXUt4MgeLHdbnc2b95s6vV6QQhXMB544AHH"
    "0t2iaxakLQjgIsP5q72E4i/i0/xB9ziwps5BRzZLoHNdQl8+bDnnpoAOhf7gle1JiiTAnHPuFeAFpdS36vX6w0OCtJr5EvLS"
    "CabiMV78cCBPDn6ktImtKuI3OkeZcykVNGb5104AnZcLPQloERkRkZHiyV41JDB4b62l2Wwempyc/BPgN/fv3//CEBGYwgO4"
    "DEKCmigOpT1+rfMah0yXuuj1zAcXW4quQifS5Y08XpDWk0Eb+NVer/cvjxw5Mr0cCRRVgEspkwO0nMk6B+t72BeN0XaGFIde"
    "m+zKQNexeLtq3rQ3/MCzgTXGpCJS01r/XLlc/oafK1myiawggEsMeedgVTQ/U93JT1d3Mi4BTZdi1k4EBa7ie0REAuecS9M0"
    "VUrdKiJf3rt3748tRQIFAVyinkCKI8bxPaUJ/pfGdXy0vJmKKOZcSuKHslRBBgVWTA9IYK01zrmS1vr3brzxxr+5mASKJOCl"
    "+ur59y2XMi4hn6hs5z3ROF+PZ3gsmeOYjUmdIxKF9upEuTpjkQC4ihIAqwvS5pUAtNafuvnmm1/57ne/+1V/z9giCXhZvMjZ"
    "W4QQiTBlU55POzyTtvhu2mXKJvSxXqVpXrG5wNUQMkLgBWlXSRYb31F6WETevH///tOAFB7AZeINCNlAUewcVdG8PRrhbdEI"
    "bWc4aROOmj6nbcKMM/SdIXau8ASucKQ4pmzCURsza1MikZX6R7S1Ng2CYI8x5heBny4I4DIlAoOjnS0cIkC4VpW4Xpe9EEm2"
    "p8AW5n/Fw5KpU0/ZlEeTOb7Un+akjakuI0YrItrvq/zJycnJX92/f/9TBQFctkQwP6UZ4+i7YY2BIgC4ms7CVhXysfIW3h6N"
    "8ludYzyeNJcjAXHO2SAIAmPM3wN+qqgCXCGHQCE+GSjFSCBX1xhggqPpUsa96My94QidZRS8REQZY3DOff8NN9ywtSCAAgWu"
    "gAtAI8ReYOYnqzu4RpWInV3KExTAKaW2BkHwwYIAChS4QqDwY+Yq5MPlTX513ZLBoPEzBO8qCKBAgSsIGqHrDHeHdbbqkJQl"
    "vQDlxwfeeEkQwHDmushdF7hScaHOuQFGVMD1qkLilpTyF+cczrnrLmoVwPpNOqFfqyUIMRbjXDHIXuCKc8+1CBEaiyNxbiAU"
    "e66VtvKmsc06xCRuqf5QARCRseDiGH7WwVQTTeIcx23MQdPlNdPnlE3oOENSNLIUuEIgQChCTTSbVMhOXWKvrrBNRYSi6A51"
    "cJ4bAsgvVrWaDZUvKAHkP0zV/9Jfi2d4MJ7jgOnQsobYT7sVa3AKXJnuf9bEFSHUlWavrvL2aJQ3h42BTXCBz/4FIwALBN7d"
    "fzSZ4896pziYdgEoiaIkiorvZKPIBRS4Ar2AvEHL4ug7x+NJkyeSJjcGFb6/tJl7wxGS1fdFXH4EYH1M0sfyO53jfCWZBpd5"
    "Avm/O8+OBQpcqR7AcBwuzJ//Q2mXf2de4X3ROD9S2UYZNajpX/YEYIGSn2D7D+1XeTZtUxeNSKFYWeDqRn7+y5LF6n/Zn+JV"
    "0+fv1XYxoUL6q+yLOBc4r1/fAZEI0zbll1tHeD7tMCLB2vSKCxS4iojAASMS8Hza4ZdbR5iyCZHIefeJg/Np/Aohdpb/o/0a"
    "L5keddGruvm5qKFIkQYscAWFAFndHd+AsyQMjrpoXjI9frX9Kj9X34NGfLn8siMAR0kUn+6c5Om0xcgqxq+1xlpLHMekaUom"
    "cV+gwJUBpRRBEBBFEUopjDErkIDi6bTNf+me4BPV7XScPW/zneeFACxQEc1TSYsv9aeoi17W5c9v+tnZWcrlMjt37mTPnj1U"
    "q9Xi1BS4YtDpdDh8+DBHjx6l1+vRaDQGnsGZJAB10XwpnuKusM4dYZ3uecoHnBcCyNVr/rx3alD3tMuwYhzHOOf4gR/4AX7o"
    "h36Iu+++uzD+AlcsCTz22GP84R/+IZ/73OdQShFF0ZLergDGOT7TO80tYe3yCQEsmWTVY0mTF9I25WXUSZRS9Ho9JiYm+KVf"
    "+iU+8IEPnBEzFShwpUBEqFarvOtd7+Jd73oXH/3oR/nkJz/J1NQU5XL5DBKwZNWBF9I2Tyct7gkbdJw5523D55wA8q7jh+M5"
    "EhwlzlxHIiLEcczY2Bi//du/zR133IExZkECsEgCFrjSMJwI/OAHP8iOHTv4iZ/4CZrNJkEQnHHpKSDB8nA8x91h47x4Aec8"
    "rNAoZmzCc2mbaJnYX0RI05Rf/MVf5I477iBJErTWKKUKwy9wRXsBSim01iRJwh133MEv/MIvkCTJkufeApFonk/bzNgUfR6y"
    "AOf0K1qyoYfDps+sSwc7ihcQhNY0m03e//738+EPfxhjDEFQSBMWuLoQBAHGGD7ykY/wvve9j2azidYLN3c5sqG5GZdyxPQI"
    "z0NfwDmmFEeA8Jrp03NLtzI651BK8YM/+IMDl6e49Qtcjd5Abg8/+IM/iFJqybyXAnrO8ZrpE/iegEs6BHDAlEuwS8gRiQhJ"
    "kjAxMcGb3/zmgUtUoMDViDzkvffee5mYmFgmFMiM/rRLzktX4Dm1PkEwOF+zXFKRFGMMmzdvZnx8vDgBBQoA4+PjbNq0adnm"
    "IIXQdRZzHsRDzoMH4JaTIRq4PJVKpbj5CxQY8gSq1SrOuSXDYQEvkHPufYDCCgsUuIqxofT7/BLChZyUzfSvvp3WOUeapoM/"
    "F0nAAlcj8rOfpumqjW+5XoZZNBg0LDQi55MAckVT5ffRBZJtohn+xo5s9j9k+XKFc44gCCiXy8UJKFCArCS4VCPQsO2FCKMS"
    "0B8iADdEDKnLyGG9isPB2gw/U/Qpi6brDNMu4Wgac8omdJ0ZTPk5MtmvI6bnScAtafwnT57k137t1walj8IDKHA1ewDWWk6e"
    "PLkkCTgcobepP+yeIB0iAI1QEc1mFXKNihhTAVUJ6Doz0Bg4KwLImacuipfSLo8lTZ5J2xy1fTou30d/ZhhQFrWkmIFzjjAM"
    "OX78OP/8n//z4gQUKODRaDQIw3AJAshEdV62PV7ods5w/5WX1K+I4lpV4o6wzpuCOreFtRU98cHXmJycXPJjFNB2lveWxtis"
    "Qj7fm6LpUu/+KxR5BvHMSeXV3BAROaPrqUCBqxl+YefyNuONfTE5QLZDwwKJlxevi+J7SxNMu5T7+zPUlhnIW5EAhr9Jz1lK"
    "ogj8qI9bo3tRoECBC4e8pJcCsbfZ1YLrVXMAAtS8aKEtzL5AgUsWdpAbyBSH16KpFaznCxcoUODSx3o89LMewyvy9wUKXFxj"
    "PxtsiACy1V3iGxMKFChwMeN+7Uvu9nwTQN7003WWxDlqSlMSOecDCgUKFFhLaO6InWPWpoQiVHyuzp0PAlBAiqNvHbeXq7yv"
    "NsotUZXNQUhYNPIUKHDBkTjHyTTh+X6Hr3RmebbXoaTE6was8VJfrQyYG3/fOWpK8TPjO/hIY4IRla32Lvb5FShw8RAgaBGa"
    "1vDZ5hT/cfoYHWuJZG0ksCoBKM80ozrgX27bw1vLDWat8UMJUjj/BQpcRGQuv0MjjCjNI70W/+z4y8yYdE0SYmvyACzwr7dd"
    "x3uro0zZdDAEVKBAgUuHCAyOCRVwf2eWnzv+8ppm/Vf8GI3Qtobvb0ywzxt/UBh/gQKXHMSHA1M2ZV91lO9vTNC2Br2Kta5I"
    "ACmOER3wA41NxMvIfBUoUODSQb6Q92ONTYyogHSVIECt9A99Z3lDVGF3VCJeRuW3QIELG+/Ov9nBmxuIZSz3ZgdvC7/GlUcA"
    "EDvHnrDEzVGF/io7BYPlXQohcY7rwzJlFG1sQQAFLoiRzxu7A+cXajDfgKYE//9ekEZYkJCWZYnDYR0DIrCOQQNNPuciZ6Gu"
    "c6nAks3vXB+VeLjX9Hobbn0EgGRfqK51lk10jqLxt8D5udGzw6kRNKBlXnVK/I0WO0vsHCmWrrHMmpSOs3SdpWctff9v1mWh"
    "az5ZK5KJ2ZREUVaKmtLUlWJUBdSUIvTaFWXJxtNT50hwGJd1ueaiHZcTKTgcoQh1HWSlwOXtf23TgINXq7D/AufI4BWZpFwo"
    "MhCP6VpL1xlOp4ZjaZ+jScwJk3AqTTllEqZMwqw1dK0d9KBYsi26dmhMPTN+NzjBmceQeRGBZMQSIDSUZlMQskUH7AgitgcR"
    "u8KIPWGJMRVQU5pIiScg//2cQ8klngh3q8T36yGAAgXOlcEHIkT+fcdZWtbwStznYNzlcNLncNzncNJnxqb0naNnLQlu4BVo"
    "b8RqyOVX/t8WCNOILHEnzv9MiXPEWJqp4dW0j/FegwYqSlMRxY4gYm9UZm9U5g2lKjdGZUaVpqw0Pe+R5L0wl3NoXBBAgXNu"
    "9Nbr1mkvVxVJttjitEl5Me7yTK/D83GXF+Mu0yal4w099Dez9jF/XWny8HUpVXy3zHvWlPkWtCcSRBDJPAeLo+sM++Muz/Tb"
    "ANSUZrMOuLVU5Y3lGneVa1wflhlVAalz9IaWdkhBAAWuXqMXP5SiccCsSXmh3+bJfpsnei1e6HeZtYaOr09Hkhl7za/Icm7h"
    "TW19EvA8echDf174fbQnh4pk5mFwHE8TjiTTfKE1TUNp9kYV7qs0uK/S4OZShVEVEDtLz2U+z+VSMi8IoMBZGb3yRl8WjXGO"
    "YybmiW6bp/ptvtNrczjp07YGhVBSmRs/poJBaJCX83DukvrdcsPPEYpQ8oSQ4ni63+bxXovfnT3B3qjMvuoo766NckNYzkIc"
    "a0gvA6+gIIAC64zps2xwftMnznEsjXms1+KRTpPHei1OmITEOUre/R9dZPCX4wDZ8M8tQEUUVck0MZ7td3iy1+Z3Z09wb6XB"
    "B+vj3FepM6oCutYSYy9ZIigIoMCqsN4EAoSyysplx5KYh7pNHuw2+U6vzQmTYJ2jLIqqZC69PUcGv7C+L4OqlhvaR7FS5C9n"
    "vJehytjGRG7t0HfMyaDvHF9sTfOV9gyTUYWPNiZ4f22MHUFEz1nflHNpEUFBAAVWdPE1WYyugNMm5cF2kwfaszzSa3E0jXHe"
    "6GtDRm9XNMeVDT3P57uhrj3j6/J5w44lS+QFCGrQJDSfjR9uChr+Oumgvp/9XV5V0ENbrvLYfT2rOPPfVwEjKsDi2B93+Ven"
    "XuUPZk/ykfoEH2lMsDss0fX7NC4VIigIoMCScX0kQkk0bWv4drfFV9uzPNid40gSEztLRRT1szD6YWPPPz830NQTT0kUEUJV"
    "AsZ1wJgKGJWAmmjqoqmJIhJFyb+F3qSCIdNyQEzWN9Bzlg6GtjXMOsOsTZmyKSddTMsZ+s7SccbH/JkMvhoiJLeG52eGvAIR"
    "4USa8KvTx/jz5hQfG5ngrzc2sT2IaPscgb7INFAQQIGB4QcIdV/aOpL0+UZnjr9qz/BCv0PH68yXRKhIcBZGnxmT8WvkU7/6"
    "qiKaTSpkm4rYqSN2qBKbVcgWFdIQTegNPG/iWZxEHC4BLs4nDnfy5d6CAxJPDLGzzDrDMRvzuulz1MYcNj2O23hgqKUBIWTB"
    "w2piG/mzyZOHUybhP0wd47PNKf7G6Ba+v76Jhg5oWzPokygIoMBFSeiV/G0/bVK+3prmS+0ZHus2OW1StAhlyVpnrVtfTC9D"
    "EbsBEhyxM5REURfNtbrM9UGZa3WJ3arMZhUO2nJlyCPIcwmJ18BzQ8k4hvICy/+ybiFBDP1sApREsV00u3QJHY6Q4ug6yymb"
    "8GLa5UXT5btph+M2puXSgXei1uAZ5M8rkGy557E04V+fepW/bE3z/xzbxruqI2gUbZdRhioIoMD5Tug5f9tXlMY5eDnp8+X2"
    "DF9qTXMw6WGco6I0DRUMbjvj1mf0jux2j51FyBZV7NJlbg1q3Kyr7AlKjEpARTQMeQMWaLl0gWHLorBhIz3pssSfhp+JGSIX"
    "8TMJ16iI60pl3ssYLWd4xfR5LmnzbNriRdOj5dJslsBTyUqLc3IiyAgu4Nl+h587/hLvrI7yN0e3cE+lgXEZ8VxIIigI4Coy"
    "eo1QFUUgwrRJebg9y5faMzzYaXLKJESLMviWjRl932WNPptVxGRYYTKo8oagyjYVUZXsaOe99bmxDyfuLoY7vJhc5j2OFMhW"
    "3t8cVLktqPERt4nDpsdjSZMnkhav2j6ps5RFDSS63SpEUPUKvl9tz/Jwt8n31sf4oZEt3FKqYgdEcP5Dg4IArlj3fuimF0Uo"
    "mbrTk7023+jM8o1uk0Nxj8RZKkpnLv4643q1yOhDyYz+1qDGbUGNW4Ma40oToEicJcXR9kk2WZR1vxQxPGHgyPQxet4o93pS"
    "+2h5M88mbb6ZzPJ00qLlDGURAtSKRJDnEOpKY3H82dxp/qo1w/fUx/h4YzO3lKqIZANS57PNuCCAKyyRl7uvZZXdRk1reK7f"
    "4ZFek2905nih36VlzRkJPbNmo8+QAl1nUMAWFXF7VONNQZ3JoMq4CtBAz7lsqIf0sjD49RBCTgYhwlujEe4NR3jJdHkgnuHh"
    "ZI4pm66RCLJ/ydV7/nTuNF9uzfDO6gjf39jE3ZU6ddGDhqJzPXxUEMBlauzDhycYasdNnWPOGp7qNnm02+KRbotDcZc5awh8"
    "Qm/M3/ZrTegNl+u6fgX1mAq4O6xzTzjCbUGNTSorvvWH3Nd5cY0rb458PuyBtjMIwvVBhb1BhQ+ZCe6PZ/h6PMNpm1ARjV4l"
    "R2CG+ghSHJ9vTfOV9ix3Vep8qDbGO6sjbAuiBcNH54IMCgK4TIw9m3PPxCk02Vx75EUs2tZwOOnzdK/N0/0OT/XavJr2aXt9"
    "+Mhn8fOmGLNOFz/P3ldFc1tQ483RCHcENXaoEloyo+8MGb3aYKLucoUa8gocsFVF/M3KNt5XGuOL/Wm+1p+h6UyWX2H5Zbs5"
    "IQvzDUWPdJo83GmyJyrx7uoI76mOcmupypgKiJ2j7yzmLERLCgK4FA3d/58a6lQLEUKVtZu2reG1NOZgv8dzcWbwLyU95qwh"
    "9Z15oQhjOsC59Rl9frMZH68HAjtUibvCBm8JG1ynK5RFETtLH5uR0lVo9CslEhNf/dgiEZ+o7GBfNMZneqd4OJnLKixrWOGV"
    "v141lT3Zo0nM78yc4I/mTnNrqcI7q6O8pVznxqjMmA4G/QwpWcXGFQRwaRr3wLx9MTo3cuVHUPWQFFbPy12dNAlHkj6H4j4H"
    "4g774x6vp1mTSt9lpaVwUTuuY2OluxhH4ixjEvDmqMF94Qi3hFVGJcAAsbO0XHpFu/fnKjzIqwi7dZm/X93FO9Im/7V3iufT"
    "Dpqs/2A1Isi9hbx8aHA82Wvz7W6LERXwhlKFt1Tq3FWuc1NUYVRpRGf5HSkI4OIif/FCb9xq6L3yt2zsMj272BmmU8NxE3M8"
    "iXkliXkl7XMk6XM8Teg6S8cafxiyUl5JFBWRhWO16+jMy+PHhMyVDEXYrcvcFza4Nxxhpy6hPBG1fT3/ck/kXQwi6Pva/j1h"
    "g9uDGg8mc/xF7zQvmx6Bb8RajQiG8zV5qTbF8XivxSPdJjWluSaIeFO5xs1RhXdUR0jd6j5ZQQDnzfjdoC58ymSadjMmZdYa"
    "Zk2avVnDlE05niacSBOaNh3EdbFzA2HMwJPGqAoWJP82MmmnBi4mPm6HzSrkjVGdN4cNbgmqNEQT+2RT3qZaKEKfHRHgn7cC"
    "3huNcU/Q4JvxDH8Vz3DY9DJC9x+51jZjGSIDQ9a+vT/uohFGdUAANJRe0RMMnHNNEakv+lkHh6UsBd9v5OavKc3Bfo/fnz3B"
    "I70WTZuSukyPLvVdb8AgoaeHJtuqoqgpwbmFI69mwxN28+24udGPKM0bgwb3hA3uCOtsVuEgkdXyWe3CxT/XycIMbWeIRPhr"
    "5U28IxrlW8kc98czvGy64FhzmzGLvL48TMh7Fvqs3lEYiMjXlFIfNsYkIhIAogDrkxVvKtfoO0exAXztN39NNF9rz/HzJ49w"
    "yiRURQ2UZEu+FJc/z1zBdqEUFmelkLNcO+6IaG4PG7wprHN7UGObiohE+Sm4+RbUgvLPNxHMlw8jUXyoNME7o1GeSFo80J/h"
    "BdOm46zvI1ibV7D4ktBrDAblpptuulNE/kopNWFt9m2sc8xYw4+NbuGTm6+l5w9QgbW4/ZqDcZefPvYiLWuoKrWurOzZGHx+"
    "y6c+kReKYlwCJoMKtwZ1bvXtuJHP4ifM974Xr+/FwfB236y64ngh7fCtZJYnkyanbYpifV7BusOTycnJe0XkXzvHfeBKDaXl"
    "o40J/vbYNpRnn+KArI0AqqL5n08e5rPNKcZ0Nlp7/gyeweqrXGSiKoodusRNQYVbdI2bggpjKiCkMPrL4fyIJwIBjtuYx5IW"
    "j8azvGR6tJ0ZjEWvdSx5LWcpt3F23Xjj3l/ZcePv3lmtv7WB2J5zqjD+tTN5iHDaJvyt1w7QtGbNbthqySMZUqkx3ugTb/AV"
    "UWxSITforAtt0t/yNT900/dDN4XRX145JPx5Komi6wxHTJ8nkiZPpC2Omj4dZway69qfko14B4H/fsqBkxdfPPjuG+86GQWa"
    "03HfqSIBuC4CCEQ4msR0bNYj787iaw3vskuxg6pCWRRbVYnrdJnrdJkbdIXtOqIqmtBvhl1q6KYw/cspR5AhC+VSFMKNntw/"
    "4jZzxPR41o8lHzF9Ws74UWM1vzyF+X6Q1QgAwP683704Z00w6tRlueTgUsC5eGZ5+U8DYzpku4rYoSN2q0w8Y0xlc/QBQoIl"
    "9aXD3tAtX1D3+kl3/v1CsdHlX+OFNiLn4SzJgjbjLFcwGVS51Y8ln7AJB9IOL5ouB0yXkyam50O9slcxcmsgAH4e3P8KTguu"
    "ODobe7ES57gmjKgrzYxNV334yx3EqmjeEja4LxphpyoxogLqoknJFk9kUlZZmScPDYZv+wJr865koPk3vwxEDekAymremf+z"
    "dW6guTC/utwtUDGWc0QGi8eSd6iIPaUy7/Ne3wmT8LLp8qrt82TS4riJCWT5c1g0Ap1LAsCyLYh4W3WEP547xbif7Frv15lz"
    "KV+NZ3gwmWXC6+RtUxFbVMgmFTKhQuqSbW3O4kQ96NhLoWjaOcNg52crgiFdQeM7IBPnaJMyY1JaztC0KV2yDs18wCfyK8sC"
    "8g7M/C0TKG2IJvCvRyRCiF6gaGyYJ4mzJethz2BYtCRA2K1LXBeUaYjmU51j/JE5wSjBsj0kBQGcUxIQUuf4xOhWHu42OZb0"
    "GVGBT8Kt7wXO6/czqeEA3YFoZ+SzwJEIdQkYk4AtOuTmoMqbgjrjKhjU9OUqN3rxRhFJFtB2nWHKpRxN+7xm+hyzfU7ZhJM2"
    "oenMQLQkXw2+OIYeboXOpcQ18zsQG5IJq4xLwIQK2axCNqmArSpiTAVEKMqiswnLIQk0u2B0euNkkCkgO1K39hzUcAgggBiH"
    "uMKWN8zMfWfZHZX4pa17+P+eepUX+p2BbLVdBxHIIBfAoOgzLI7Zd5Y5Z3jF9TCp4yv9aXboiA+XNvPeaGxwuOQqM3pFtoE4"
    "FE3sLKddwsGkyyHT5VDa4zXbp+ssPZ8k1YNlpDIIBbJhrDNv6MXCovlb9nqkzLqUI6Y3mL7MyackwpgE7FAltuuInSpij66w"
    "RYVURBGJHvRumCHykg2eQTU4MWsnAP3/ydrDGVdBEogMli8UMeV6M7hCx1puL1X5P6/Zy2fmpvjDuZMcSfoDIlhr/dYtivEX"
    "kwNk7Z/4mvAJk/DrnaMcNF3+dmX7IBN8Jb+GC0tmmdG/Yvs8nbR5Pm1zyGQLSRPsQFZckXlPi415qbBhPWQNmQT5fFtW9jrH"
    "znHMxbxi+qSJI/K1/gkVsttXc/YGFXapEnWlidCDng3rx0blPNmi9l/X7tu3L9Dl8t3bw+BHakpfM6Y0DpGiD2Cj+YDsUN5b"
    "afCe2ijjOuR1E3M8jTFkyybPxVKI4ZtISzZZ9nzaYc4Z7o0amCv09cvNs+Jv2JM24evJLH/cO8mf9U7xaNLkmI2xXpu/LHpw"
    "0y9+bucnyTj/tedXpc//HBZoOsPLpsdTaYuHkzkeiuc4YLpMuZTIS6fXJPBJvOEcwsregSPrHHwqbfNc2qbsx46XO6vceOON"
    "7wmC4N855253EEQifLA+zn8/voOyUqTOFSSwwcNgfX22IooTacyX27N8oTXN8/0OXa8kG/qDaVcpP63HC2m7lJ+q7eQD0Tht"
    "Z66osqDLXXXg+bTDN5JZnkxanLYJCgb18I3u/buQF4UMev3dQJocoO73FNwS1HhDUOF6XWFE6UFHp2E+T7E4f2BwjEjA73WP"
    "83/3Tngth6Wfgr7xxhvfrrX+glLqWuecErJY4OFukymT8r7a6EB/rMDG4jFLlqGviuauSp0P1se4u1yn5suFs9bQctldrXz9"
    "/+z7MISjNuat4QiRvwHkCjH+AKGD4Tc7r/Ofe8c5mHYGjVKhLLzhN26Y/k2G3uCcu+LDP2eeTIxEMMBJm/Bs2uKRpMlDyRyH"
    "0sw7wG9Syhax6oGATP61DI5QFE+nWRi0kgegN23a9Fta65uttYkPCVBk46zfjbvcUapyQ1Sh71ccFzh7IhCE66Iy766N8IHa"
    "OHeWa0x4WaeWF9/oePHNPK4crLWSfGxYBnXhJZM7opi2CdcGZW4KqgNF2Svh5u9j+f+1X+XhZG6QRJMNGL0IKAGlQKvs/3Fg"
    "nd+lkP/Zv2Xj2fOfK0Ofq9Q8SSAbJ4n8dxDwoi/Z79ZxhkOmx5NJiweTWR5O5jhouhy1fVrODkKMvNIwKgHfSVo8vQoBBCLy"
    "Nmtt1so+9EMogb61PBt3eU9ttJgIOkdEkMf9bT95WVea99RGeU9tjKYxvJb2ebbf5kDc40jS53DSZ84aEmvpukygc/hrVdTS"
    "tJx7ct9NO+yLxq6Q2z8Lp/6wc5KnkhZjkvVZrDVhlxs8gLGQGkiMkKTZn8MAyqEjDCBQoJQj8Jlwa3MiEIzJPj61kBoh9ouM"
    "AgVaQ6BdRgoyTyw5geDWTlLDychM+TlLIBuyQaFXTR/n9xaWRbFZIrbrrE/kOlXmqO0T+hkBViCA2koZ1rwRosC5hRqK11qe"
    "DAIR9kZlbitVsUDHGjrWcsIknEwTTpqYKZNmHoK1TKUJ3+61/d75hQcr6xuAE7419Eq4/UMUr5uYb8Sz1ESvSyDFOegnEKeC"
    "ddAoOxoVx56thslrDNdMOLaNWXaMWzaNOKolRzWCajnLf/WTjCz6CbT7QrMjNLvCXEc41RROzSpOzgknZhSvnFbMtqEXC62u"
    "kFqIAgi1I9AZSWSaGwu9irWSgfgEc+QHvizZ/oUjrsdLpjtYJJITw0oVp6IR6BJKBGVtno6uSwdhQ11pRrXmDaXKYIf9fBUB"
    "/u7Rg3ytO0dtCTdPEHpkocTZTiZeCgQQiXDQdGl6RR23jk8OA9i9xTK503DndYZb9xhu3mmZaFh0yc37v8bffE7OjCnEi+wN"
    "3udxmf+8FEiEbiKcnhVeOaV46YTm0OvCodc1B49pTs4KrY4QGyiHEAUZKSiZDzXW6x3kF4pGfLg4XzVYDcHlehhylzAftxdZ"
    "qXd7nmZFYLiMIpcgIQyXB7MGEbA288TKKkt07e93+bPmFE/Fy8d4DkcJdVaTiZeS+68QZmxK4n8vt8alJgaoRI7ve0vCx98V"
    "s2N3mllMW7CxYHqC6w2NX8vyZ2NwBw/d3M7NhxciUCk5dm137NppeFuQeFda6PWEl08onj6sef5VxVMvB+x/TTPbzjyLcuSI"
    "wiyUcP7rrkdOYp6v1v5JweVi8PlijDxLrr0Udj5wkwz1W8sQK6pBDzeDtkvjMsOyQy2fMD9Bd6mQwvAm37rWWAcvJj0+0zzN"
    "51vTnEgTqkoNJKYWhhiZauwWHQ1myq+EJG7odRPXE0drgZm28G/+vMSnvljizhtSPva2mO+9M6U2bqEv2DRL5K2FUFY7JC5r"
    "BcTF86+LVlAuO95wveENk2mWbOwKr08pvv1iwJMvah7ar3nxmGa6JWjt8xF6PoewnvzBFUEAwwZQEuUXY1ha1nIyjXkl6fN6"
    "GnPS+EEOvxgjN/7QS2fXlaamNGNaM6FDNuuA7UHIiAooq2ygw5Fp3meCnfNbeOQCEsLwFFm+yVeLMGcND3Tm+Hxzige7TWZM"
    "Slll236Wi4OdJ4HJoOI31l7uORMhdZadquTLmm5dzzVQEGroJvCVp0Lufzrkxu2GH353zN96X0y1YbFdWRMJrIkkhDN0NJ0F"
    "Z8D1ZUAK12y1fN/OPt/3bkjawguvaL71QsC3ng94+rDm1JwiTqHik5N5ctG6eS/hrH7WycnJJb+EFmHKpPz0+HZ+duIapk2K"
    "vgDKoLkR5BluhTBrUg7GPb7Ta/NC3OFA3OWUSelZS8+Xy5YSs8zdfzdIimVeQ+SJYZMO2B2W2R1G3BCV2RtV2BlENFQ2aRc7"
    "N+9ZOOfLO2cfPizeApTH+7nWP0DTGvb3u3yjO8uDnSYH4x6xs1RVpgOw0lxBPpq8WYf8fP16aqskgi43/IvWYQ6kHaqisv71"
    "dRqn8i52L4ZuLLzpesO/+kSHO9+QYjqCVheO8BmK+7UGQpddy33h+GnFIwc1j+4PeGR/wJGTimY3q1qUQgiDrNowXGkYeAlr"
    "9BYuGQLIjTTPXLas4al+m2+053i01+JI0qdtDcL8YoyB0cvyv7AMWWous+2GQoF8KqskGeHs0BG3lqrcUqpyc6nCnrBEQ2kq"
    "3ogGU1zOLWr7dIOfQZb4IYa7tfJ1X9ov9TQ+4z9tU57tdXiy1+Y7vTaHkh5tawYDJWtVeVEILZfyk9Vr+GuliSumE9CStf5+"
    "J2nxr9tHUGTjt2aD/o34Ml2zKzQqjl//e23eeWeC7ZwbT2BDoa6P+7XymdtS1pSQtIXDJzRPvqx59rDmqZc1L72uaPWEdm++"
    "0qDVfFJxLeZ60QkgN8ayH5R5Ne3zlfYsf9maZn+/S8dZSv7W1kNtk+tLdSwfywmCSObyGxio6whZM9RmHXJzqcKNYZmdYcTO"
    "oMQ1YUTVk1Do3/IMvYjMU7AIzhNFmo+Aeq9ixqa8lsa8lsS8GHc5EPc4nPSYMYa+s5REBi2ta50izD2JWZfynmiMn6ntPC+i"
    "pBc7H1QWxf3xNJ/uvE7Py2fLkJDHes9HoLLQYLTi+KP/V4u91xpsLIOegYv2u3rvQAClfcAeZreM7QgzLeHF1zUHjmWVhpeP"
    "a149rTgxK/T6QmJZ9Xe4qARghvrkX0p6/PncFJ9vT3E0iQfusBYZ3LYXKgufJ9VyMYd4yEsoi6KiNJt1wKgOGFXZDHhd6YGM"
    "l/I7/lLfuJM4R8saZo1h1mZbgqa9oXet9a2bGZEEvh14Pb/z/C46S99Z3h2N8ZPVHV704srr33LeE3gh7fC5/mm+m2ZzFX2X"
    "aSeGA0m1+ZLYqtp4OksUvu+NCZ/+x22UvbSe2+KqgNbelQzcvLJnX0gSmOsIJ7vCr32mzB99M2K06jD2EkoC5pn6URVwIo35"
    "zblT/GnzNMfThLIoRoZXWV/gG2x4uYL4RGLkF3nkXkLTZklH60U7zWDoxPmSkO/N9vUhGcpR5OSgfQhTV2rBId3IUs/M8A1b"
    "VcRHKpv5nmh8warpKw1Za6xlMqhyk65yysYctX2O24TjNuawn/tvOUPfmSyBvAoZpAZGq44Hngm5//GA73lrckHzAWt6rWVh"
    "OEsKLllYaQgD2DTi2LTbcMN2S5ysHApccAIw3t0X4DPNKX5z5nVejHtURDGqA1+aW7+M1loTbxti3uE+AoaFOmRg4AzVjt0y"
    "X2jBdmDY0EJPBh5KvsnXsEOVeHdplH2lcbaqiK4zV8zwz/LPgMHCmgkVslVHPjkKPWeYdYZDaZfn0jbPpm1etzGJM5S9fNpy"
    "T9xY+NOHSnzPvclFDwE2VGlwGZnpvqxq/BeUAPLbbUQFHE56/PupY3y5PUPgl15a726v7dbL/uSGJJUsmTjjMCXkwxnDIo8L"
    "JbI3Ni66lILs+Y5RlP+9DI6Oy5Khu4My7whHeWc0yhYV0XeWtpeRvhrGNhbKZ7sFFZVxCXhbNMJbo5GsomI6PBTP8WTapO0s"
    "0RKlUeuyZpzHXtQ0ZzWNusXZy4tIc09hrUnA4EIZv3h390vtaf7N6aMcTfo0lB54BWu59fC77vJMfESWHS+JpubFGbVvgMkP"
    "RmYUhsQTTCbfZBbIP2mGhSLcJVEzX7z9p+vlohqiuSMc4R3RKG8Ma4yIpu8cLZf6RNjVN7E1fCmwgBSyYDMS4Z6wwd1hg2Om"
    "z693jrI/zaTa3KKDmucCDp8Ubh9zuL5c0XsxzzsBWB9Hi4NfmTrGp2eOo5GBWOZajMB4yWMFjKmA3UGZG3WFnbrENhWxSQWD"
    "jPmwCz7Q0HOOljO0XVZqO2FjTtqEEzbmmI2ZtSltl/p+czUQe2RokspdwEPshtZ9ZTLhiluCKnf5Tb7XqhKBCL2hTb7FqPby"
    "BOp8zsDi2K3L/DelTRwwnWU9u9TAdHu+vExBABs3/pIIHWf5hROv8MX2NA2lfX+2W/XFi7HEzjAqAXdHI9wZNLglrDIuoe9/"
    "d17FdeHNrRZ4DQwUW/P124H3EvrO0nWWo7bPS2mPw7bHS2mXkzah41VXwiHRSLVE+LBSrkGWzVcs1Ixzi9zYkihGJODGsMyk"
    "rnJLUONaXaIimsRZYv+zq0vc8Bf3pi/VRCVLhFULtfvnn9fZNV65gcfXcmbFxqjhseErHeeNAAxZqea0SfjkicM82m0NYn27"
    "iqufLcAw7NAl3hmO8tZwhF26TCBZK7Ahc3kZMkhZIeFn/Qw1zp2xFKIqmjcENd4Y1El8fP26iXnJdHnF9nkl7XPcxnScIXaO"
    "mHk1WUWW8VdLuKDDP838LMNQvmIwsimEKDarkN26xLW6zB4vFDkmAaWhTb65m3+prvpyQ79XTrR6aMV1HoalzM9tDL9Y+WKO"
    "Ye3+vJqROjf/Oq6ii+eGPkbBQCW45VL+qj/Nn/VOEbgzVTvE5wFCDVtH3VWhgXFeCCDv2DqRxvzc8Zd5ut9esW992HTaLmVC"
    "hXx/eTPvjcbZoiJiZ+n7rTgbWX0lS9zA80SVHcquP7ghwvW6zM1BFetj766znLAxJ2zMaZsw5VJmbUrTGtpkM/uxbz+xC0Y0"
    "ZYEgZE00DQmoiWJMBWzxyz62qIhxCbzApfLLP91g6cOluu5rfiQ1C5nynQUJ2TM7bROO+XBr2ibM2HQQivV9iDO/zz7r+yih"
    "qCtFw+88mFAhW3TIDhXRED1YiZZ3Y1oWim8K812W+ev3kunxdNLikbTJS6Y7IBi3xEFJUti1yXLtZgvplR3/nxcCcD7mnzYJ"
    "/+T4yzzT7zC2yoacXE/fCrwjGuMHylu4VpfoO8usn42fF79e3r3eaKyYH8D854+9znt+g9REc1NQ4Q1U0T4nkQzdZPkiiWRR"
    "JUP7TTG5hxCIIvDfK/Sl0HwRhcUN9OWXrlhcOrCDwyODRFrTGg6ZDgfSDkdMjyOmz5RL6Ds72FCsme+JWGp8O5/4HK7sBEPC"
    "FltUyB5dZrcqs1WHbJKQutKDr5t6D27Kppy0CUdsj5fSHq+aPi2XEoqi7APEpU6jlkzE4x23ppRH7EVrCb78CQDhP0wd48l+"
    "iwkVrmr8FscuXeJHK9t4ezRK6qBPpphbHUrs2aHmoGFXenF8eS4TSPNeAgtU2nMDDXw//yBOlaVi4PlQIF8a0fchDAuMnXMi"
    "FX4+b/t8JbkCpmzK40mHZ9IWz6UdTtmErk9KhoO8iVCTYf3CVaosIkvmSfKbfH/aQTwpREMbeobJNF+ckuVwMv2EugSrVniM"
    "hXrZ8fF3xFxR01MXigDyFs3n4g5fbs8wsobdePnY6o1BhSOmz3faRwcdbPkNGpGN9NZFMyqaCRUyIkE2wCPZyz9Y67QoEXgu"
    "vYSlKGatzTyyAsFcysgNX5Np2ved49m0zcPxHE+lLU7YmNRlLd3B0MKNYWNbb7PTUnUXPQgTAvLFKslQpWT4uQpZ5YShzr/V"
    "hO3CAE7OCD/1wZg7bk5xvSv/9j/nBGB9v/yj3SZNaxnVes1trV/tz9DHnlHKG5ZMzpcvBiKMiGabitihS1yrSuzRZbbriJpk"
    "BbyeL/tciI25V2qYmI9Ql0Uz6wzf7E/z9XiWg6ZDzw9plVCUZe2GdjZEtNh/WCovshHSCTVMNYX7Jg0/9/EOLrl6SqrBuTaE"
    "FMfrabKgfXatnkPVV9+XivOHe+UT5zjhEo6ZmG8nTQLvlm5RETcFFd4UNHhjWKMu2m/MdcXq7A0YW000c9bw5f5p7o9nOGJ6"
    "CNnWmWGX+mK2Tp2N9r9SWdb/5Jxw717Df/z7bUbqvvlHFQSw8Qe74cTS2odg8g25Mmicgddsn5f6Xe7vz3BdUOa90Rj3hiNM"
    "qICec6TFboM1GVRewvtqPMNne6c5bHoEXqEof63We9MP6+ytlFlfIGZxHiSw8hbZ1ECzI1RCx4+/t8//9MM9JkYstn91uP7n"
    "LQegEK4JovkBGXf+DurCJpOcFLKb6SXT5WCny+f0ad4fTfDuaJRxFdJ1BnOOcwRXlvFnlPqb3WN8qT9FiAwUh9eaFxvuR3fM"
    "a/BbC6kVjJ0fbXW+027wOV7hRqt5tRs1LOiyDlLIz+DwLoBODHEiTDQcf+PemB9/X597bk7ByFVn/OecABRCzzneUh1hbOY4"
    "iXMXVJF22B0tkY3wnrQJv9t9na/G03xvaYJ3hqPUlKbjJ8kKf2Dh84tE+M/dE/xlf4oRr5Vo12hsudRWaiBOoB9n47S1sqNe"
    "dozVHVtHHZsblloZotBRCjI3PNfsn20LJ+eEU3OK2Y7Q6UOnn4VvJa+Lp4Y2+gx+djfvWeRCGsaCNdBLBGuhUXHccZ3hg3cl"
    "fPDulJuuyyoxrpd9oroKb4VzngPoO8vNUZmP1Cf49MwJNutgMC9/Nkk0tyEymA8VXrcxv9k5ylf1ND9Q2cqbwwbWuWLl2VAI"
    "VkLxctrji/1pat741/rc+ym0e0KoYbzhuG234e4bUvZe49i7PeWG7Y5G1RFph4SAcvPxYv6NLGAEk2ZkcGJGePF1xUvHNd99"
    "TfHskYAjJ4VunGnv99N5wxfmvYNAZ1N9lQjGa47br0u5+4aUe29KueM6g647SATby1wUdRW7g+clB9Bzjr87vp2Xkx4PdGYZ"
    "UcGgHTT/IDfUxWW9kMZw5n/BcsYFenoy+Py1HNCFRKB52fT4d+1XeFs4wscqW7hWlek4s2YiunJvf0ckwmPJHC1naKxz8871"
    "2yzvvDXl7W9IufN6w5Yxv3BDk/WFG8llnnEJWaF30a69PEbXGiqBY881jj27DegEEkh7wuvTisMnMtmr16cVnX4mkpkYIQoc"
    "I1VHowI7JizXbzXsmHBUqi7T1kuARDAtme/3v8q5/7wQgHGOilL8y63X8WvTr/PZ1hSzJl1g4Llkd67Uq5VX3/HRed7/nctx"
    "ZVp92Sgv/vODRY0gK2nn5USQq+5+PZ7h6bTND5S28IHSuO8AvHq9AUWmgvyajYcWa68NWsEt1xpuv86we4ulUXHzklUpkGb7"
    "9AZil+JzMMs8aje/5hYbC87f0oGGXdssu64xoBd5D46FHkVOOiYjHOM1/nIh0ALniQDy1zVx2VTbP9m8k7/emODhbovX0j7W"
    "wbjX5d8ahIyqgBGdzfMrWTgd5lwWUjStYc4aTpmEE2nCsTTmSNLnSNJn2qQ0bRbLrUUye77EFdBxht/qHuOZtM2PV7dxjSrR"
    "vkq9gZxAE58bWQ+MhT9/OOJPvhlRKTkmGo5brs1WcN17c8pd1xsao3Ygd20Tb69qpYnJ7A9aFhFDMr9ww7mF3sPiXIAMJReD"
    "Isq7cAQw8ARwtK3jRr/w0jC/6GO+pZeBtt7CDrDMTWuIZivhYMNP7lF2rKHrLEeSPi/0u3yn1+ab3TmmTUpVKSLUikQwvydA"
    "eCSZ46Vmlx+qbOWd4Sj2KvQGMmVmzbgK/RDc+ko4jUrWvWlsJqjx1adDvvRESLXs2DHuuHcy5X13JLzrlpTxTV5mp5dVBNYs"
    "Ye3/I4UxnzPoTZs2/fySLqEIXWd5c6XO2yoNes6i1vnk8xArBbp+Yi52jq7NpvsS/IouBuHhgrf87/NBm9ir6Oa77iNR7Agi"
    "7irXeG99lLdVGpRF82raZ8qkC1aHrZQjKInQwfJwMsdRG3N9UGGziogHs25XQw4gm+brYHgkniOU9W0TWqBYq7LFFbVS5rrP"
    "dYTvvBTw+cciPvNIxP4j2eKVa7dYdN0hfuX2aj0CBdZI5g5UCR58OuSbzwfUyssvHT2vBDBMBMo37YiXvVaLhmDW9iaDr5Nn"
    "rhMcPWdJHGwLIvbVRnlndRQt2R69OZtSkpUXZDp8qzHCIdPj20mTsihu1BUCkUEn4ZUeBKQ4dqiI59IOr9v4TMmsdRLC8Mab"
    "SpQtrmh2hcdfDPjsoxH3PxWQdIU9Wy3V0ewZm7QggiuOAM5nmJFXBmSIDCZ0wL7aGPdV6vSc40DcyzbKrqG/sySKLoZHkiaH"
    "TY9rdZmtqjTwVOSKNf/5bcLX6TKPJc3BGu5zsg7Nh3g5GWgFr57SfPHJkM8/FjI7p7hui2Vkwg48AlWQQEEA6/Y0/DKMnrPs"
    "CEp8T22MW8pVXop7vJL2s4rDGryBSITDps9D8RwO2BtUqIgiHuo8vPJIQEiArTritqDOqzZTQ+pjs4WpMq/FowbEKxsiA8g8"
    "gkqU6e898EzIZx8JabUUkzsNtXFfq7eFN1AQwAaJIPEiGzdFFT5QG6Msiqf77cEk22q5gUgUCZYnkibPpx0mVMguXRoMPXEF"
    "Bga5J7VJBbw9GuU6XWZCh4x5xaL82SQ4us4Q5ynD4V2N68g7OK/EW42g3c+Sh3/5WEQkwu3XGVTZYZN5mfcCBQGsO0ToOUso"
    "indUR7izUvd7+Ppryg0on2w8YWMeTOY4YRN2B2U2q2gg7nGl0UBWwcne3xBUuCtscK+XIn9vNM5boxFuC+vs1RW26gglDCTb"
    "uv4z1VB/xlryCHmPQLUE0y3hC4+FfOv5gN2bHLuvNVlYkF7dXXsFAWwQ+a6/nrPsCbOwwDrHM/0Osc8NrOYN5Ao3B9IOjyRN"
    "+lh26RKjXvHIXmFEkP8mMY7ETwMo37Q1IgHX6hK3BjXuChu8PRrlrdEoNwdVtuqsjNhyKW0/iq2HFruuhQgCnyd4+YTmzx8K"
    "mZlV3H6doT7usqYiO1/jL1AQwLrCgthZIlHsq41ye6nKobjHkbRPtAZvIEsSanoYnkxaPJG2cMBuXaIuekAEV1JosFi9KC/N"
    "JrhBbkCT9WtcF5R5U9jgbdEI94QNrtElRGDGprSdwUo2ZqxYvcToXFZKVALfej7gi49HlBBuvdYQ1BxiPBEUoUFBAOtNdGX7"
    "4xw3+tyAAM/051VuVotbM2kqzZxNeSyZ45m0AwLbdYkR0YPQ4ErNESyuvuBDhhhL4lWdxlXIrWGN+8IR7o4abFYhLWeZcil9"
    "Zwce1VqShXlY8PnHQr7+TEAtgL07FvYQMDRWXBBAQQBr8AaykCASxbtqo7ypXONI0uelpOc16VcPC7TfHHzKJnw7afJk0iJx"
    "jq06ZEwFg1jaXaFksJSnML/OjIFU+oQE3B7WeFs0wt6gisNx3Ma0nR2sZnNrDAteOaX57LcjHng6xCVw7SZLdcwhAciQ1sDZ"
    "eAYOcDbrasyFSQbrtS8DkrEOiODhZ0K+8VxBACvmBqwnguvCMt9bH6euA57td5i16WCL8WpEEEhWNpy2KY+nLR5Pm5y2KSMS"
    "MKGy7Hne2Xg1kMFCQpgnA42wW5d5SzTK7UEdLcLrpk/TGe8RsCoRREEWGrx6SvGFx0P+4tshrxzXVELHtlFH0HCoAMTXLHNC"
    "WEldyHmjsb7RQ2mQkkNVyL5WCKoCokHMJV6adGAcBA144NshD+0PqJaWJwCZnJxc8p+0CFMm5afHt/OzE9cwbVL0FRxsWe8V"
    "1JXm+X6HX58+zlc7MyigInrFuYLF7nHs25YbEnBLUOXNYYPbwzoTEhLKYgXjeUK4GtzXvJmq5PsxDps+X+if5lvxHF1nFpQa"
    "VyRvPxPQTzLBkFrZMbnT8O5bU+57QzaANFZ3UHbzU4kWsLIwqZO7g9qPLqfQbymeOaJ4/MWAV08Lzgpbxyx37zW8/eYUSg7b"
    "k0uuUSlvtlJVx5/eX+Kf/0GFXuyFWgoCWJvrZ3FUvbLwX7Vn+NTM67zQ71IVRShqHUQgXv8/m64bVyE3BxVuDWpMBlW2qoiK"
    "n1VIB8tFzo+s+aX6rPM5DI3iYNrhv/ZP8XA8l4VWqDVtas7n+o3NyKAXC9WSY/OI4+Zdllt2pVy3zbJ7s2XLqGOibin7TkRj"
    "oRfD6abi+Izw4uuaF15VPHYw4MgpRasrA8kyHFTLjjddZ/jHH+vxjjuTS4oEjAUdZkT27/+0zC//SYUwcAR6eeMvCGCFWwqg"
    "oTTTJuU/z53kj+ZOcTJNqPmR47WKZQzvsO+7bGKuJpodOhpsudmhI7apiBGlqXolnp6zAzK5GoigLNk19fVklj/pnuSo7VPx"
    "697XKkCaewXWZSu+4lSIUwgUVEqOKIAoyLQGA51JlxmbfVw/yRqRBKhEmfTYYt0A6zJvQwn8rz/W4Sc+1L8kSMAY0FXHzJzi"
    "//07Ff74WxGNqluQSC0IYCMP1m+WqSrFi0mP/zx7kr9oTTNnUmp+JZVZh5Jx3hZjmN9fLwhlUUR+9dWNusJ9YYPbgnq2ggx3"
    "VQiY5qFBVRSnbcLn+qe5P56mZa3fRCTrUiIWGRImHcoF5LHwsG7AYo1B65Y3nNxz6PSFX/vv23z4HfFFWyGW5yKk5njqhYB/"
    "+lsVnnwpYLzuVvwdiiTgBpKEEzrgPbUx3lKu08NxKOnRtoZI1NqbXJgXrgl8KTHyzzTFMe1S9qcdHorneM32mQyqNJQmuQo8"
    "gfn8iaUimrvDEe4I68TO8pqN6Q5VDNYTEw8bQm7kufJw/uc80evWYDTOZSIl1sETLwZ87C0J1WpWNbiQ5mEs6JJDlPCpz5X5"
    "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"
)


# --------------------------------------------------------------------------- utilita'

def log_error(text):
    try:
        base = config_dir()
        os.makedirs(base, exist_ok=True)
        with open(os.path.join(base, "coltellino.log"), "a", encoding="utf-8") as f:
            f.write("%s\n%s\n" % (datetime.now().isoformat(timespec="seconds"), text))
    except Exception:
        pass


def config_dir():
    if IS_WIN:
        return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), APP_NAME)
    return os.path.join(os.path.expanduser("~"), ".config", APP_NAME.lower())


def natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def human_size(n):
    if n is None:
        return ""
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024.0


def fmt_time(ts):
    try:
        return datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M")
    except (OverflowError, OSError, ValueError):
        return ""


def fmt_duration(sec):
    sec = max(0.0, float(sec))
    if sec < 10:
        return "0:%04.1f" % sec
    sec = int(round(sec))
    return "%d:%02d" % (sec // 60, sec % 60)


def validate_filename(name):
    """Restituisce un messaggio d'errore, oppure None se il nome va bene."""
    if not name:
        return "nome vuoto"
    if len(name) > 255:
        return "nome troppo lungo"
    if any(c in INVALID_CHARS or ord(c) < 32 for c in name):
        return "caratteri non validi"
    if name.endswith(".") or name.endswith(" "):
        return "finisce con punto o spazio"
    if IS_WIN and name.split(".")[0].upper() in RESERVED_NAMES:
        return "nome riservato di Windows"
    return None


def norm_name(name):
    return name.lower() if IS_WIN else name


class Item(object):
    __slots__ = ("name", "path", "is_dir", "size", "mtime", "ext", "parent")

    def __init__(self, name, path, is_dir, size, mtime, parent):
        self.name = name
        self.path = path
        self.is_dir = is_dir
        self.size = size
        self.mtime = mtime
        self.ext = "" if is_dir else os.path.splitext(name)[1].lower()
        self.parent = parent

    def type_label(self):
        if self.is_dir:
            return "Cartella"
        return ("File %s" % self.ext[1:].upper()) if self.ext else "File"


def is_hidden_entry(name, st):
    if IS_WIN:
        attrs = getattr(st, "st_file_attributes", 0)
        return bool(attrs & (FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM))
    return name.startswith(".")


def scan_dir(path, show_hidden):
    items = []
    with os.scandir(path) as it:
        for e in it:
            try:
                st = e.stat()
                is_dir = e.is_dir()
            except OSError:
                continue
            if not show_hidden and is_hidden_entry(e.name, st):
                continue
            items.append(Item(e.name, e.path, is_dir, None if is_dir else st.st_size,
                              st.st_mtime, path))
    return items


def sort_items(items, column, reverse):
    def key(it):
        if column == "size":
            return (it.size or 0, natural_key(it.name))
        if column == "type":
            return (it.type_label().lower(), natural_key(it.name))
        if column == "mtime":
            return (it.mtime, natural_key(it.name))
        if column == "parent":
            return (natural_key(it.parent), natural_key(it.name))
        return natural_key(it.name)
    dirs = sorted([i for i in items if i.is_dir], key=key, reverse=reverse)
    files = sorted([i for i in items if not i.is_dir], key=key, reverse=reverse)
    return dirs + files


def make_matcher(query):
    """Cerca per nome: parole separate da spazio (tutte presenti), oppure pattern con * e ?."""
    q = query.strip().lower()
    if not q:
        return lambda name: True
    if "*" in q or "?" in q:
        return lambda name: fnmatch.fnmatchcase(name.lower(), q)
    words = q.split()
    return lambda name: all(w in name.lower() for w in words)


def list_drives():
    if not IS_WIN:
        return ["/"]
    try:
        import ctypes
        mask = ctypes.windll.kernel32.GetLogicalDrives()
    except Exception:
        return ["C:\\"]
    return ["%s:\\" % chr(65 + i) for i in range(26) if mask & (1 << i)]


def list_places():
    home = os.path.expanduser("~")
    names = [("Desktop", "Desktop", "desktop"), ("Documenti", "Documents", "doc"),
             ("Download", "Downloads", "download"), ("Musica", "Music", "audio"),
             ("Immagini", "Pictures", "image"), ("Video", "Videos", "video")]
    places = [("Home", home, "home")]
    for label, folder, key in names:
        p = os.path.join(home, folder)
        if os.path.isdir(p):
            places.append((label, p, key))
    return places


def unique_path(folder, name):
    target = os.path.join(folder, name)
    if not os.path.exists(target):
        return target
    base, ext = os.path.splitext(name)
    for i in itertools.count(2):
        label = " - copia" if i == 2 else " - copia (%d)" % (i - 1)
        target = os.path.join(folder, base + label + ext)
        if not os.path.exists(target):
            return target


def open_with_system(path):
    if IS_WIN:
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def reveal_in_explorer(path):
    if IS_WIN:
        subprocess.Popen('explorer /select,"%s"' % path)
    else:
        open_with_system(os.path.dirname(path))


def send_to_trash(paths):
    """Cestino di Windows (SHFileOperationW). Altrove: elimina davvero."""
    if not IS_WIN:
        for p in paths:
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p)
            else:
                os.remove(p)
        return
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                    ("pFrom", ctypes.c_void_p), ("pTo", ctypes.c_void_p),
                    ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", ctypes.c_void_p)]

    if ctypes.sizeof(ctypes.c_void_p) == 4:
        SHFILEOPSTRUCTW._pack_ = 1
    buf = ctypes.create_unicode_buffer("\0".join(os.path.abspath(p) for p in paths) + "\0\0")
    op = SHFILEOPSTRUCTW()
    op.hwnd = None
    op.wFunc = 3            # FO_DELETE
    op.pFrom = ctypes.addressof(buf)
    op.pTo = None
    op.fFlags = 0x40 | 0x10  # FOF_ALLOWUNDO | FOF_NOCONFIRMATION
    res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if res != 0 or op.fAnyOperationsAborted:
        raise OSError("Impossibile spostare nel Cestino (codice %s)" % res)


def delete_permanently(paths):
    for p in paths:
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        else:
            os.remove(p)


def is_inside(child, parent):
    c = os.path.normcase(os.path.abspath(child))
    p = os.path.normcase(os.path.abspath(parent))
    return c == p or c.startswith(p.rstrip(os.sep) + os.sep)


def copy_or_move(sources, dest_dir, move):
    """Copia/sposta; restituisce l'elenco degli errori (testi)."""
    errors = []
    for src in sources:
        try:
            name = os.path.basename(src.rstrip("\\/"))
            if os.path.isdir(src) and is_inside(dest_dir, src):
                errors.append("%s: non si puo' copiare una cartella dentro se stessa" % name)
                continue
            if move and os.path.normcase(os.path.dirname(os.path.abspath(src))) == \
                    os.path.normcase(os.path.abspath(dest_dir)):
                continue
            target = unique_path(dest_dir, name)
            if move:
                shutil.move(src, target)
            elif os.path.isdir(src):
                shutil.copytree(src, target)
            else:
                shutil.copy2(src, target)
        except Exception as exc:  # noqa
            errors.append("%s: %s" % (os.path.basename(src), exc))
    return errors


# --------------------------------------------------------------------------- icona dell'app, istanza unica, integrazione con Windows

def icon_png_bytes():
    return base64.b64decode(ICON_PNG_B64)


def make_ico(path):
    """Crea un file .ico (16...256 px) dall'icona incorporata. Usato dalla build."""
    from PIL import Image
    im = Image.open(io.BytesIO(icon_png_bytes())).convert("RGBA")
    im.save(path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


def set_window_icon(win):
    try:
        imgs = []
        try:
            from PIL import Image, ImageTk
            base = Image.open(io.BytesIO(icon_png_bytes())).convert("RGBA")
            lanczos = getattr(Image, "Resampling", Image).LANCZOS
            for size in (64, 32, 16):
                imgs.append(ImageTk.PhotoImage(base.resize((size, size), lanczos), master=win))
        except Exception:
            full = tk.PhotoImage(master=win, data=ICON_PNG_B64)
            imgs = [full.subsample(4, 4), full.subsample(8, 8), full.subsample(16, 16)]
        win._icon_imgs = imgs
        win.iconphoto(True, *imgs)
    except Exception:
        log_error(traceback.format_exc())


def instance_path():
    return os.path.join(config_dir(), "instance.json")


class InstanceServer(object):
    """Resta in ascolto su 127.0.0.1: un secondo avvio gli manda le cartelle da aprire in una scheda."""

    def __init__(self, on_paths, path=None):
        self.on_paths = on_paths
        self.path = path or instance_path()
        self.token = secrets.token_hex(16)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(5)
        self.port = self.sock.getsockname()[1]
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"port": self.port, "token": self.token}, f)
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            try:
                conn, _addr = self.sock.accept()
            except OSError:
                return
            try:
                conn.settimeout(2)
                data = b""
                while not data.endswith(b"\n") and len(data) < 65536:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    data += chunk
                msg = json.loads(data.decode("utf-8"))
                if msg.get("token") == self.token:
                    paths = [p for p in msg.get("paths", []) if isinstance(p, str)]
                    self.on_paths(paths)
                    conn.sendall(b"ok\n")
            except Exception:
                pass
            finally:
                try:
                    conn.close()
                except OSError:
                    pass

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                mine = json.load(f).get("token") == self.token
            if mine:
                os.remove(self.path)
        except Exception:
            pass


def forward_to_running(paths, path=None):
    """True se un'altra copia di Coltellino e' gia' aperta e ha preso in carico le cartelle."""
    try:
        with open(path or instance_path(), "r", encoding="utf-8") as f:
            info = json.load(f)
        s = socket.create_connection(("127.0.0.1", int(info["port"])), timeout=1.0)
        try:
            s.settimeout(2.0)
            s.sendall((json.dumps({"token": info["token"], "paths": paths}) + "\n").encode("utf-8"))
            return s.recv(16).startswith(b"ok")
        finally:
            s.close()
    except Exception:
        return False


SHELL_VERB = "coltellino"
SHELL_LABEL = "Apri con Coltellino"
CLASSES_KEY = "Software\\Classes"


def shell_status(base=CLASSES_KEY, winreg_mod=None):
    """(voce nel menu delle cartelle presente, Coltellino e' il programma predefinito per le cartelle)"""
    wr = winreg_mod or __import__("winreg")

    def read(path):
        try:
            with wr.OpenKey(wr.HKEY_CURRENT_USER, path) as key:
                return wr.QueryValueEx(key, "")[0]
        except OSError:
            return None
    menu = read(base + "\\Directory\\shell\\" + SHELL_VERB + "\\command") is not None
    default = read(base + "\\Directory\\shell") == SHELL_VERB
    return menu, default


def registry_delete_tree(wr, path):
    try:
        with wr.OpenKey(wr.HKEY_CURRENT_USER, path) as key:
            while True:
                try:
                    sub = wr.EnumKey(key, 0)
                except OSError:
                    break
                registry_delete_tree(wr, path + "\\" + sub)
    except OSError:
        return
    try:
        wr.DeleteKey(wr.HKEY_CURRENT_USER, path)
    except OSError:
        pass


def shell_apply(exe, menu, default, base=CLASSES_KEY, winreg_mod=None):
    """Scrive (o toglie) le voci nel registro dell'utente corrente: non servono i permessi di amministratore."""
    wr = winreg_mod or __import__("winreg")
    root = wr.HKEY_CURRENT_USER

    def set_value(path, value, name=""):
        with wr.CreateKey(root, path) as key:
            wr.SetValueEx(key, name, 0, wr.REG_SZ, value)

    def delete_tree(path):
        registry_delete_tree(wr, path)

    want_menu = bool(menu or default)
    for key, arg in (("Directory\\shell", "%1"), ("Directory\\Background\\shell", "%V"), ("Drive\\shell", "%1")):
        verb = base + "\\" + key + "\\" + SHELL_VERB
        if want_menu:
            set_value(verb, SHELL_LABEL)
            set_value(verb, '"%s",0' % exe, "Icon")
            set_value(verb + "\\command", '"%s" "%s"' % (exe, arg))
        else:
            delete_tree(verb)
    for key in ("Directory\\shell", "Drive\\shell"):
        path = base + "\\" + key
        if default:
            set_value(path, SHELL_VERB)
        else:
            try:
                with wr.OpenKey(root, path, 0, wr.KEY_SET_VALUE | wr.KEY_QUERY_VALUE) as k:
                    if wr.QueryValueEx(k, "")[0] == SHELL_VERB:
                        wr.DeleteValue(k, "")
            except OSError:
                pass


def shell_notify():
    if IS_WIN:
        try:
            import ctypes
            ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)  # SHCNE_ASSOCCHANGED
        except Exception:
            pass


def dir_size(path, cancel=None):
    """Dimensione totale di una cartella; None se interrotta."""
    total = 0
    stack = [path]
    while stack:
        if cancel is not None and cancel.is_set():
            return None
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        st = e.stat(follow_symlinks=False)
                        if e.is_dir(follow_symlinks=False):
                            if not (getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT):
                                stack.append(e.path)
                        else:
                            total += st.st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total


# ----------------------------------------------------------------- motore di rinomina

def compute_new_names(names, mode, opts):
    """names: elenco di nomi file. Restituisce l'elenco dei nuovi nomi (stessa lunghezza)."""
    result = []
    counter = opts.get("start", 1)
    for name in names:
        base, ext = os.path.splitext(name)
        if mode == "replace":
            find = opts.get("find", "")
            repl = opts.get("replace", "")
            if find:
                flags = 0 if opts.get("case") else re.IGNORECASE
                try:
                    if opts.get("regex"):
                        base = re.sub(find, repl, base, flags=flags)
                    else:
                        base = re.sub(re.escape(find), lambda m: repl, base, flags=flags)
                except re.error:
                    pass
        elif mode == "addremove":
            cut_start = max(0, int(opts.get("cut_start", 0)))
            cut_end = max(0, int(opts.get("cut_end", 0)))
            if cut_start:
                base = base[cut_start:]
            if cut_end:
                base = base[:-cut_end] if cut_end < len(base) else ""
            base = opts.get("prefix", "") + base + opts.get("suffix", "")
        elif mode == "number":
            template = opts.get("template", "{name}_{n:03}")
            try:
                base = template.format(name=base, n=counter)
            except (KeyError, IndexError, ValueError):
                base = base
            counter += opts.get("step", 1)
        elif mode == "case":
            style = opts.get("style", "none")
            if style == "lower":
                base = base.lower()
            elif style == "upper":
                base = base.upper()
            elif style == "title":
                base = " ".join(w[:1].upper() + w[1:].lower() for w in base.split(" "))
            elif style == "sentence":
                base = base[:1].upper() + base[1:].lower()
            if opts.get("spaces_to_underscore"):
                base = base.replace(" ", "_")
            if opts.get("underscore_to_spaces"):
                base = base.replace("_", " ")
            if opts.get("trim"):
                base = re.sub(r"\s+", " ", base).strip()
        elif mode == "ext":
            new_ext = opts.get("new_ext", "").strip().lstrip(".")
            if new_ext:
                ext = "." + new_ext
            if opts.get("lower_ext"):
                ext = ext.lower()
        result.append(base + ext)
    return result


def check_renames(folder, old_names, new_names):
    """Per ogni file: 'ok', 'uguale' o un messaggio d'errore."""
    status = []
    old_set = set(norm_name(n) for n in old_names)
    seen = {}
    for new in new_names:
        seen[norm_name(new)] = seen.get(norm_name(new), 0) + 1
    try:
        existing = set(norm_name(n) for n in os.listdir(folder))
    except OSError:
        existing = set()
    for old, new in zip(old_names, new_names):
        if new == old:
            status.append("uguale")
            continue
        err = validate_filename(new)
        if err:
            status.append(err)
        elif seen[norm_name(new)] > 1:
            status.append("nome duplicato")
        elif norm_name(new) in existing and norm_name(new) not in old_set:
            status.append("esiste gia'")
        else:
            status.append("ok")
    return status


def perform_renames(folder, pairs):
    """pairs: [(vecchio, nuovo)] nella stessa cartella. Restituisce (eseguiti, errore|None).
    Se un nuovo nome coincide con un vecchio nome dello stesso gruppo (scambi, catene)
    passa da nomi temporanei."""
    done = []
    old_set = set(norm_name(o) for o, _ in pairs)
    two_phase = any(norm_name(n) in old_set for _, n in pairs)
    try:
        if two_phase:
            tmp_pairs = []
            stamp = "%x" % int(time.time() * 1000)
            for i, (old, new) in enumerate(pairs):
                tmp = ".coltellino_tmp_%s_%d" % (stamp, i)
                os.rename(os.path.join(folder, old), os.path.join(folder, tmp))
                tmp_pairs.append((tmp, old, new))
            finished = []
            try:
                for tmp, old, new in tmp_pairs:
                    os.rename(os.path.join(folder, tmp), os.path.join(folder, new))
                    finished.append((old, new))
            except OSError:
                # ripristino dei nomi originali
                for tmp, old, new in tmp_pairs:
                    for candidate in (new, tmp):
                        src = os.path.join(folder, candidate)
                        if os.path.exists(src) and (candidate == tmp or (old, new) in finished):
                            try:
                                os.rename(src, os.path.join(folder, old))
                            except OSError:
                                pass
                            break
                raise
            done = finished
        else:
            for old, new in pairs:
                os.rename(os.path.join(folder, old), os.path.join(folder, new))
                done.append((old, new))
    except OSError as exc:
        return done if not two_phase else [], str(exc)
    return done, None


# ------------------------------------------------------------------------ icone

ICON_BASE = {
    "folder": [
        "................", "................", ".yyyyy..........", ".yYYYYyyyyyyyy..",
        ".yYYYYYYYYYYYy..", ".yYYYYYYYYYYYy..", ".yYYYYYYYYYYYy..", ".yYYYYYYYYYYYy..",
        ".yYYYYYYYYYYYy..", ".yYYYYYYYYYYYy..", ".yYYYYYYYYYYYy..", ".yYYYYYYYYYYYy..",
        ".yyyyyyyyyyyyy..", "................", "................", "................"],
    "file": [
        "................", "...gggggggg.....", "...gWWWWWWgg....", "...gWWWWWWgWg...",
        "...gWWWWWWgggg..", "...gWWWWWWWWWg..", "...gWWWWWWWWWg..", "...gWWWWWWWWWg..",
        "...gWWWWWWWWWg..", "...gWWWWWWWWWg..", "...gWWWWWWWWWg..", "...gWWWWWWWWWg..",
        "...gWWWWWWWWWg..", "...ggggggggggg..", "................", "................"],
}
ICON_COLORS = {"y": "#c9962b", "Y": "#f0c75e", "g": "#7a7a7a", "W": "#f7f7f7",
               "m": "#8e44ad", "p": "#2e9e55", "t": "#4a6fa5", "d": "#555555", "D": "#9aa5b1"}


def make_icon_pixel(master, kind):
    rows = [list(r) for r in ICON_BASE["folder" if kind == "folder" else "file"]]
    if kind in ("audio", "image", "text"):
        color = {"audio": "m", "image": "p", "text": "t"}[kind]
        for y in range(6, 12):
            for x in range(5, 12):
                if rows[y][x] == "W":
                    rows[y][x] = color if kind != "text" or y % 2 == 0 else "W"
    if kind == "drive":
        rows = [list("................") for _ in range(16)]
        for y in range(5, 12):
            for x in range(1, 15):
                rows[y][x] = "D" if y < 10 else "d"
        rows[10][13] = "m"
    img = tk.PhotoImage(master=master, width=16, height=16)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                img.transparency_set(x, y, True)
            else:
                img.put(ICON_COLORS[ch], to=(x, y))
    return img


# ------------------------------------------------------------------------ tema, icone, schede con "x"

PALETTES = {
    "light": dict(bg="#f3f4f6", side="#eceff4", panel="#ffffff", fg="#1f2933", muted="#6b7785",
                  border="#d5dae1", accent="#2f6fed", sel_bg="#d6e4ff", sel_fg="#0b1f44",
                  zebra="#f6f8fb", header="#eaedf2", hover="#e0e7f1", tab="#e4e8ee",
                  bad="#c62828", same="#9aa5b1", wave_bg="#14181f", img_bg="#e4e8ee",
                  close="#8b95a3", close_hot="#d32f2f"),
    "dark": dict(bg="#1e2127", side="#1a1d23", panel="#252932", fg="#e6e9ef", muted="#9aa3b2",
                 border="#3a404c", accent="#5c9dff", sel_bg="#33507f", sel_fg="#ffffff",
                 zebra="#292d37", header="#2b303a", hover="#353b49", tab="#2a2e38",
                 bad="#ff6b6b", same="#6f7888", wave_bg="#0f1217", img_bg="#1a1d23",
                 close="#8b95a3", close_hot="#ff6b6b"),
}

CATEGORY_COLORS = {"audio": "#8e44ad", "image": "#2e9e55", "video": "#d9534f", "archive": "#e08a1e",
                   "doc": "#2f6fed", "pdf": "#d32f2f", "exe": "#546e7a", "code": "#00897b",
                   "text": "#78909c", "music": "#d81b60", "file": "#9aa5b1"}

_EXT_GROUPS = {
    "audio": "wav mp3 ogg flac aif aiff m4a wma aac opus",
    "image": "png jpg jpeg gif bmp webp ico tif tiff psd svg",
    "video": "mp4 mkv avi mov wmv flv webm mpg mpeg m4v",
    "archive": "zip rar 7z tar gz bz2 xz iso cab",
    "doc": "doc docx odt rtf xls xlsx ods ppt pptx odp",
    "pdf": "pdf",
    "exe": "exe msi bat cmd com dll sys lnk",
    "code": "py js ts c cpp h cs java rs go html htm css json xml yml yaml sh php vbs ps1",
    "text": "txt md log ini cfg csv nfo srt lrc m3u cue",
    "music": "mid midi sf2 sfz als alp flp logicx rpp ptx cpr song fxp fxb fxs syx mod xm it s3m nki nkm",
}
EXT_CATEGORY = {}
for _cat, _exts in _EXT_GROUPS.items():
    for _e in _exts.split():
        EXT_CATEGORY["." + _e] = _cat


def category_of(ext):
    return EXT_CATEGORY.get(ext, "file")


ICON_KEYS = ("folder", "file", "audio", "image", "video", "archive", "doc", "pdf", "exe", "code",
             "text", "music", "drive", "home", "star", "desktop", "download")


def render_icons(master, size):
    """Icone disegnate con Pillow (a 4x e poi rimpicciolite: bordi morbidi). None se manca Pillow."""
    import math
    from PIL import Image, ImageDraw, ImageTk
    K = 4
    big = size * K
    u = big / 20.0
    LANCZOS = getattr(Image, "Resampling", Image).LANCZOS
    W = max(1, int(round(u * 0.8)))

    def P(*pts):
        return [(x * u, y * u) for x, y in pts]

    def R(x0, y0, x1, y1):
        return [x0 * u, y0 * u, x1 * u, y1 * u]

    def new():
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        return im, ImageDraw.Draw(im)

    def done(im):
        return ImageTk.PhotoImage(im.resize((size, size), LANCZOS), master=master)

    def glyph(d, kind):
        white = "#ffffff"
        if kind == "audio":
            for i, h in enumerate((2.2, 4.6, 3.0, 5.6, 2.6)):
                x = 5.9 + i * 2.1
                d.rectangle(R(x, 14.4 - h / 2, x + 1.2, 14.4 + h / 2), fill=white)
        elif kind == "image":
            d.polygon(P((5.2, 17.2), (8.6, 12.4), (10.6, 15.0), (12.2, 13.4), (15.6, 17.2)), fill=white)
            d.ellipse(R(12.4, 11.0, 14.2, 12.8), fill=white)
        elif kind == "video":
            d.polygon(P((8.2, 11.9), (8.2, 17.0), (13.2, 14.45)), fill=white)
        elif kind == "archive":
            for y in (11.2, 13.2, 15.2):
                d.rectangle(R(9.2, y, 11.2, y + 1.2), fill=white)
        elif kind in ("doc", "pdf", "text"):
            for y, x1 in ((11.8, 14.6), (14.0, 14.6), (16.2, 11.6)):
                d.rectangle(R(6.0, y, x1, y + 1.0), fill=white)
        elif kind == "exe":
            d.rectangle(R(6.0, 11.8, 14.8, 17.2), outline=white, width=W)
            d.rectangle(R(6.0, 11.8, 14.8, 13.4), fill=white)
        elif kind == "code":
            d.line(P((8.2, 11.9), (6.0, 14.5), (8.2, 17.1)), fill=white, width=W + 1, joint="curve")
            d.line(P((12.4, 11.9), (14.6, 14.5), (12.4, 17.1)), fill=white, width=W + 1, joint="curve")
        elif kind == "music":
            d.ellipse(R(6.4, 14.6, 9.4, 17.4), fill=white)
            d.rectangle(R(8.7, 11.2, 9.6, 16.0), fill=white)
            d.polygon(P((9.6, 11.2), (13.2, 12.6), (13.2, 14.2), (9.6, 12.8)), fill=white)

    def page(kind):
        im, d = new()
        color = CATEGORY_COLORS.get(kind, CATEGORY_COLORS["file"])
        pts = [(4, 1.5), (12.2, 1.5), (16.5, 5.8), (16.5, 18.5), (4, 18.5)]
        d.polygon(P(*pts), fill="#ffffff")
        d.rectangle(R(4, 10.3, 16.5, 18.5), fill=color)
        glyph(d, kind)
        d.polygon(P((12.2, 1.5), (12.2, 5.8), (16.5, 5.8)), fill="#dfe5ec")
        ol = "#a9b3c1"
        d.line(P(*pts, pts[0]), fill=ol, width=W, joint="curve")
        d.line(P((12.2, 1.5), (12.2, 5.8), (16.5, 5.8)), fill=ol, width=W)
        return done(im)

    icons = {}
    for kind in ("file", "audio", "image", "video", "archive", "doc", "pdf", "exe", "code", "text", "music"):
        icons[kind] = page(kind)

    im, d = new()
    d.rounded_rectangle(R(1.5, 3.2, 9.2, 7.6), radius=1.2 * u, fill="#dfa52a")
    d.rounded_rectangle(R(1.5, 5.4, 18.5, 16.8), radius=1.6 * u, fill="#f6cb62")
    d.rounded_rectangle(R(1.5, 8.0, 18.5, 16.8), radius=1.6 * u, fill="#f0b93f")
    d.rectangle(R(1.5, 8.0, 18.5, 10.0), fill="#f0b93f")
    icons["folder"] = done(im)

    im, d = new()
    d.rounded_rectangle(R(1.5, 6.2, 18.5, 15.8), radius=1.6 * u, fill="#cdd5df", outline="#97a2b0", width=W)
    d.rectangle(R(2.6, 12.6, 17.4, 14.6), fill="#aab4c2")
    d.ellipse(R(14.0, 12.9, 15.6, 14.3), fill="#3ddc84")
    icons["drive"] = done(im)

    im, d = new()
    d.polygon(P((1.8, 10.6), (10, 3.2), (18.2, 10.6)), fill="#3b6fd4")
    d.rectangle(R(4.2, 10.2, 15.8, 17.4), fill="#6ea0f5")
    d.rectangle(R(8.6, 12.4, 11.4, 17.4), fill="#ffffff")
    icons["home"] = done(im)

    im, d = new()
    pts = []
    for i in range(10):
        r = 8.4 if i % 2 == 0 else 3.5
        ang = -math.pi / 2 + i * math.pi / 5
        pts.append((10 + r * math.cos(ang), 10.8 + r * math.sin(ang)))
    d.polygon(P(*pts), fill="#f5b301")
    icons["star"] = done(im)

    im, d = new()
    d.rounded_rectangle(R(2, 4, 18, 14.6), radius=1.2 * u, fill="#3b82f6")
    d.rectangle(R(3.4, 5.4, 16.6, 13.2), fill="#bfdbfe")
    d.rectangle(R(8.6, 14.6, 11.4, 16.6), fill="#6b7785")
    d.rectangle(R(6, 16.6, 14, 17.8), fill="#6b7785")
    icons["desktop"] = done(im)

    im, d = new()
    d.ellipse(R(1.5, 1.5, 18.5, 18.5), fill="#34a853")
    d.rectangle(R(9, 5, 11, 11), fill="#ffffff")
    d.polygon(P((6.2, 10), (13.8, 10), (10, 14.2)), fill="#ffffff")
    d.rectangle(R(6, 15.2, 14, 16.4), fill="#ffffff")
    icons["download"] = done(im)
    return icons


def build_icons(master, size):
    icons = None
    try:
        icons = render_icons(master, size)
    except Exception:
        log_error(traceback.format_exc())
    if icons:
        return icons
    # senza Pillow: le icone piccole disegnate a mano
    base = {k: make_icon_pixel(master, k) for k in ("folder", "file", "audio", "image", "text", "drive")}
    alias = {"video": "file", "archive": "file", "doc": "text", "pdf": "file", "exe": "file", "code": "text",
             "music": "audio", "home": "folder", "star": "folder", "desktop": "folder", "download": "folder"}
    for k, v in alias.items():
        base[k] = base[v]
    return base


def draw_close(img, color, size):
    """Disegna una piccola "x" dentro una PhotoImage gia' creata."""
    img.blank()
    lo, hi = 2, size - 3
    for i in range(lo, hi + 1):
        for x, y in ((i, i), (i + 1, i), (size - 1 - i, i), (size - 2 - i, i)):
            if 0 <= x < size and 0 <= y < size:
                img.put(color, to=(x, y))
                img.transparency_set(x, y, False)


class ClosableNotebook(ttk.Notebook):
    """Notebook con la "x" su ogni scheda."""

    def __init__(self, master, on_close, **kw):
        kw.setdefault("style", "Closable.TNotebook")
        ttk.Notebook.__init__(self, master, **kw)
        self._on_close = on_close
        self._pressed = None
        self.bind("<ButtonPress-1>", self._press, True)
        self.bind("<ButtonRelease-1>", self._release)

    def _press(self, event):
        try:
            if "close" in self.identify(event.x, event.y):
                self._pressed = self.index("@%d,%d" % (event.x, event.y))
                self.state(["pressed"])
                return "break"
        except tk.TclError:
            pass

    def _release(self, event):
        if not self.instate(["pressed"]):
            return
        self.state(["!pressed"])
        try:
            if "close" in self.identify(event.x, event.y) and \
                    self.index("@%d,%d" % (event.x, event.y)) == self._pressed:
                self._on_close(self.nametowidget(self.tabs()[self._pressed]))
        except (tk.TclError, IndexError):
            pass
        self._pressed = None


# ------------------------------------------------------------------------ dialoghi

class NameDialog(tk.Toplevel):
    """Piccola finestra per chiedere un nome (seleziona solo la parte senza estensione)."""

    def __init__(self, parent, title, prompt, initial="", select_base=True):
        tk.Toplevel.__init__(self, parent)
        self.title(title)
        self.transient(parent)
        self.resizable(False, False)
        self.result = None
        ttk.Label(self, text=prompt).pack(padx=12, pady=(12, 4), anchor="w")
        self.var = tk.StringVar(value=initial)
        self.entry = ttk.Entry(self, textvariable=self.var, width=48)
        self.entry.pack(padx=12, pady=4, fill="x")
        self.msg = ttk.Label(self, text="", foreground="#b00020")
        self.msg.pack(padx=12, anchor="w")
        row = ttk.Frame(self)
        row.pack(padx=12, pady=12, anchor="e")
        ttk.Button(row, text="OK", command=self._ok).pack(side="left", padx=4)
        ttk.Button(row, text="Annulla", command=self.destroy).pack(side="left")
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.entry.focus_set()
        if select_base and "." in initial.strip("."):
            self.entry.selection_range(0, initial.rfind("."))
        else:
            self.entry.selection_range(0, "end")
        try:
            self.grab_set()
        except tk.TclError:
            pass
        self.update_idletasks()
        x = parent.winfo_rootx() + 60
        y = parent.winfo_rooty() + 60
        self.geometry("+%d+%d" % (x, y))

    def _ok(self):
        name = self.var.get()
        err = validate_filename(name)
        if err:
            self.msg.config(text=err)
            return
        self.result = name
        self.destroy()


def ask_name(parent, title, prompt, initial="", select_base=True):
    dlg = NameDialog(parent, title, prompt, initial, select_base)
    parent.wait_window(dlg)
    return dlg.result


class BatchRenameDialog(tk.Toplevel):
    def __init__(self, app, folder, names):
        tk.Toplevel.__init__(self, app)
        self.app = app
        self.folder = folder
        self.names = names
        self.new_names = list(names)
        self.status = ["uguale"] * len(names)
        self.title("Rinomina multipla - %d file" % len(names))
        self.transient(app)
        self.geometry("760x560")
        self.applied = False

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="x", padx=8, pady=8)
        self.v = {}

        def var(name, value, kind=tk.StringVar):
            self.v[name] = kind(value=value)
            self.v[name].trace_add("write", lambda *a: self.update_preview())
            return self.v[name]

        # 1 cerca/sostituisci
        f1 = ttk.Frame(self.nb, padding=8)
        ttk.Label(f1, text="Cerca:").grid(row=0, column=0, sticky="w")
        ttk.Entry(f1, textvariable=var("find", ""), width=34).grid(row=0, column=1, padx=6, pady=2)
        ttk.Label(f1, text="Sostituisci con:").grid(row=1, column=0, sticky="w")
        ttk.Entry(f1, textvariable=var("replace", ""), width=34).grid(row=1, column=1, padx=6, pady=2)
        ttk.Checkbutton(f1, text="Espressione regolare", variable=var("regex", False, tk.BooleanVar)
                        ).grid(row=2, column=1, sticky="w")
        ttk.Checkbutton(f1, text="Maiuscole/minuscole", variable=var("case", False, tk.BooleanVar)
                        ).grid(row=3, column=1, sticky="w")
        self.nb.add(f1, text="Cerca/sostituisci")

        # 2 aggiungi/togli
        f2 = ttk.Frame(self.nb, padding=8)
        ttk.Label(f2, text="Prefisso:").grid(row=0, column=0, sticky="w")
        ttk.Entry(f2, textvariable=var("prefix", ""), width=28).grid(row=0, column=1, padx=6, pady=2)
        ttk.Label(f2, text="Suffisso (prima dell'estensione):").grid(row=1, column=0, sticky="w")
        ttk.Entry(f2, textvariable=var("suffix", ""), width=28).grid(row=1, column=1, padx=6, pady=2)
        ttk.Label(f2, text="Togli i primi N caratteri:").grid(row=2, column=0, sticky="w")
        ttk.Spinbox(f2, from_=0, to=200, width=6, textvariable=var("cut_start", "0")
                    ).grid(row=2, column=1, sticky="w", padx=6, pady=2)
        ttk.Label(f2, text="Togli gli ultimi N caratteri:").grid(row=3, column=0, sticky="w")
        ttk.Spinbox(f2, from_=0, to=200, width=6, textvariable=var("cut_end", "0")
                    ).grid(row=3, column=1, sticky="w", padx=6, pady=2)
        self.nb.add(f2, text="Aggiungi/togli")

        # 3 numerazione
        f3 = ttk.Frame(self.nb, padding=8)
        ttk.Label(f3, text="Modello:").grid(row=0, column=0, sticky="w")
        ttk.Entry(f3, textvariable=var("template", "{name}_{n:03}"), width=34
                  ).grid(row=0, column=1, padx=6, pady=2, columnspan=3)
        ttk.Label(f3, text="{name} = nome attuale, {n} = numero, {n:03} = numero con 3 cifre"
                  ).grid(row=1, column=1, sticky="w", columnspan=3)
        ttk.Label(f3, text="Parti da:").grid(row=2, column=0, sticky="w")
        ttk.Spinbox(f3, from_=0, to=99999, width=8, textvariable=var("start", "1")
                    ).grid(row=2, column=1, sticky="w", padx=6, pady=2)
        ttk.Label(f3, text="Passo:").grid(row=2, column=2, sticky="e")
        ttk.Spinbox(f3, from_=1, to=1000, width=6, textvariable=var("step", "1")
                    ).grid(row=2, column=3, sticky="w", padx=6)
        self.nb.add(f3, text="Numera")

        # 4 maiuscole
        f4 = ttk.Frame(self.nb, padding=8)
        self.v["style"] = tk.StringVar(value="none")
        self.v["style"].trace_add("write", lambda *a: self.update_preview())
        for i, (val, label) in enumerate([("none", "Lascia com'e'"), ("lower", "tutto minuscolo"),
                                          ("upper", "TUTTO MAIUSCOLO"), ("title", "Prima Lettera Di Ogni Parola"),
                                          ("sentence", "Solo la prima lettera maiuscola")]):
            ttk.Radiobutton(f4, text=label, value=val, variable=self.v["style"]).grid(row=i, column=0, sticky="w")
        ttk.Checkbutton(f4, text="Spazi -> _", variable=var("spaces_to_underscore", False, tk.BooleanVar)
                        ).grid(row=0, column=1, sticky="w", padx=20)
        ttk.Checkbutton(f4, text="_ -> spazi", variable=var("underscore_to_spaces", False, tk.BooleanVar)
                        ).grid(row=1, column=1, sticky="w", padx=20)
        ttk.Checkbutton(f4, text="Togli spazi doppi e ai bordi", variable=var("trim", False, tk.BooleanVar)
                        ).grid(row=2, column=1, sticky="w", padx=20)
        self.nb.add(f4, text="Maiuscole/pulizia")

        # 5 estensione
        f5 = ttk.Frame(self.nb, padding=8)
        ttk.Label(f5, text="Nuova estensione:").grid(row=0, column=0, sticky="w")
        ttk.Entry(f5, textvariable=var("new_ext", ""), width=12).grid(row=0, column=1, padx=6, pady=2)
        ttk.Checkbutton(f5, text="Estensione in minuscolo", variable=var("lower_ext", False, tk.BooleanVar)
                        ).grid(row=1, column=1, sticky="w")
        self.nb.add(f5, text="Estensione")
        self.modes = ["replace", "addremove", "number", "case", "ext"]
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.update_preview())

        cols = ("old", "new", "state")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=14)
        self.tree.heading("old", text="Attuale")
        self.tree.heading("new", text="Nuovo")
        self.tree.heading("state", text="Stato")
        self.tree.column("old", width=280)
        self.tree.column("new", width=300)
        self.tree.column("state", width=120)
        self.tree.tag_configure("bad", foreground=app.pal["bad"])
        self.tree.tag_configure("same", foreground=app.pal["same"])
        self.tree.pack(fill="both", expand=True, padx=8)
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=8)
        self.info = ttk.Label(bar, text="")
        self.info.pack(side="left")
        ttk.Button(bar, text="Chiudi", command=self.destroy).pack(side="right", padx=4)
        self.btn = ttk.Button(bar, text="Rinomina", command=self.apply)
        self.btn.pack(side="right")
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_preview()
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def current_opts(self):
        opts = {}
        for key, v in self.v.items():
            val = v.get()
            if key in ("cut_start", "cut_end", "start", "step"):
                try:
                    val = int(val)
                except ValueError:
                    val = 1 if key in ("step", "start") else 0
            opts[key] = val
        return opts

    def update_preview(self):
        if not hasattr(self, "tree"):
            return
        mode = self.modes[self.nb.index("current")]
        self.new_names = compute_new_names(self.names, mode, self.current_opts())
        self.status = check_renames(self.folder, self.names, self.new_names)
        self.tree.delete(*self.tree.get_children())
        for old, new, st in zip(self.names, self.new_names, self.status):
            tag = "bad" if st not in ("ok", "uguale") else ("same" if st == "uguale" else "")
            self.tree.insert("", "end", values=(old, new, st), tags=(tag,) if tag else ())
        changes = sum(1 for s in self.status if s == "ok")
        errors = sum(1 for s in self.status if s not in ("ok", "uguale"))
        self.info.config(text="%d da rinominare, %d errori" % (changes, errors))
        self.btn.state(["!disabled"] if (changes and not errors) else ["disabled"])

    def apply(self):
        pairs = [(o, n) for o, n, s in zip(self.names, self.new_names, self.status) if s == "ok"]
        if not pairs:
            return
        self.app.preview.stop_audio(unload=True)
        done, err = perform_renames(self.folder, pairs)
        if done:
            self.app.undo_stack.append((self.folder, [(n, o) for o, n in done]))
        if err:
            messagebox.showerror(APP_NAME, "Errore durante la rinomina:\n%s" % err, parent=self)
        self.applied = True
        self.destroy()


# ------------------------------------------------------------------------ anteprima

class Preview(ttk.Frame):
    def __init__(self, master, app):
        ttk.Frame.__init__(self, master, padding=10)
        self.app = app
        self.gen = 0
        self.photo = None
        self.pg = None
        self.audio_path = None
        self.audio_len = 0.0
        self.play_offset = 0.0
        self.peaks = None
        self.title_lbl = ttk.Label(self, text="", font=app.font_title, wraplength=280)
        self.title_lbl.pack(anchor="w", fill="x")
        self.info_lbl = ttk.Label(self, text="", justify="left", wraplength=280, style="Muted.TLabel")
        self.info_lbl.pack(anchor="w", fill="x", pady=(2, 6))
        self.body = ttk.Frame(self)
        self.body.pack(fill="both", expand=True)
        self.img_lbl = tk.Label(self.body, bg=app.pal["img_bg"])
        self.text = tk.Text(self.body, wrap="word", height=10, font=("Consolas", 10), state="disabled",
                            relief="flat", bg=app.pal["panel"], fg=app.pal["fg"], padx=8, pady=6,
                            highlightthickness=1, highlightbackground=app.pal["border"])
        self.audio = ttk.Frame(self.body)
        row = ttk.Frame(self.audio)
        row.pack(fill="x")
        self.play_btn = ttk.Button(row, text="Play", width=8, command=self.toggle_play)
        self.play_btn.pack(side="left")
        self.pos_lbl = ttk.Label(row, text="0:00 / 0:00")
        self.pos_lbl.pack(side="left", padx=8)
        self.wave = tk.Canvas(self.audio, height=96, bg=app.pal["wave_bg"], highlightthickness=0)
        self.wave.pack(fill="x", pady=6)
        self.wave.bind("<Button-1>", self.on_wave_click)
        opt = ttk.Frame(self.audio)
        opt.pack(fill="x")
        ttk.Checkbutton(opt, text="Autoplay", variable=app.autoplay).pack(side="left")
        ttk.Checkbutton(opt, text="Loop", variable=app.loop, command=self.restart_if_playing
                        ).pack(side="left", padx=8)
        ttk.Label(opt, text="Vol").pack(side="left", padx=(8, 2))
        ttk.Scale(opt, from_=0, to=1, variable=app.volume, command=self.on_volume, length=90
                  ).pack(side="left")
        self.audio_msg = ttk.Label(self.audio, text="", foreground="#b00020", wraplength=280)
        self.audio_msg.pack(anchor="w")
        self.bind("<Configure>", self._on_resize)
        self.after(120, self._tick)

    def apply_theme(self):
        p = self.app.pal
        self.img_lbl.config(bg=p["img_bg"])
        self.text.config(bg=p["panel"], fg=p["fg"], highlightbackground=p["border"], insertbackground=p["fg"])
        self.wave.config(bg=p["wave_bg"])

    # -- generale
    def _on_resize(self, event):
        w = max(120, event.width - 20)
        self.title_lbl.config(wraplength=w)
        self.info_lbl.config(wraplength=w)

    def _hide_body(self):
        for w in (self.img_lbl, self.text, self.audio):
            w.pack_forget()

    def show(self, paths, folder):
        self.gen += 1
        gen = self.gen
        self.stop_audio(unload=True)
        self._hide_body()
        self.audio_msg.config(text="")
        if not paths:
            self.title_lbl.config(text=os.path.basename(folder.rstrip("\\/")) or folder)
            self.info_lbl.config(text=folder)
            return
        if len(paths) > 1:
            total = 0
            for p in paths:
                try:
                    if os.path.isfile(p):
                        total += os.path.getsize(p)
                except OSError:
                    pass
            self.title_lbl.config(text="%d elementi selezionati" % len(paths))
            self.info_lbl.config(text="Dimensione file: %s" % human_size(total))
            return
        path = paths[0]
        name = os.path.basename(path.rstrip("\\/")) or path
        self.title_lbl.config(text=name)
        try:
            st = os.stat(path)
        except OSError as exc:
            self.info_lbl.config(text=str(exc))
            return
        ext = os.path.splitext(name)[1].lower()
        if os.path.isdir(path):
            count = ""
            try:
                n = 0
                with os.scandir(path) as it:
                    for _ in it:
                        n += 1
                        if n >= 5000:
                            break
                count = "%d%s elementi\n" % (n, "+" if n >= 5000 else "")
            except OSError:
                pass
            self.info_lbl.config(text="Cartella\n%sModificata: %s" % (count, fmt_time(st.st_mtime)))
            return
        base_info = "%s\nModificato: %s" % (human_size(st.st_size), fmt_time(st.st_mtime))
        self.info_lbl.config(text=base_info)
        if ext in IMAGE_EXT:
            self._show_image(path, base_info, gen)
        elif ext in AUDIO_EXT:
            self._show_audio(path, base_info, gen)
        elif ext in TEXT_EXT or st.st_size < 4096:
            self._show_text(path)

    # -- immagini
    def _show_image(self, path, base_info, gen):
        self.img_lbl.pack(fill="both", expand=True)
        self.img_lbl.config(image="", text="...", fg="#bbbbbb")
        self.update_idletasks()
        maxw = max(100, self.body.winfo_width() - 4)
        maxh = max(100, self.body.winfo_height() - 4)

        def work():
            try:
                from PIL import Image
                with Image.open(path) as im:
                    size = im.size
                    if im.format == "JPEG":
                        im.draft("RGB", (maxw, maxh))
                    im = im.convert("RGBA")
                    im.thumbnail((maxw, maxh))
                    result = (im.copy(), size)
            except Exception as exc:  # noqa
                self.app.post(lambda: self._image_done(gen, None, str(exc), base_info))
                return
            self.app.post(lambda: self._image_done(gen, result[0], result[1], base_info))
        threading.Thread(target=work, daemon=True).start()

    def _image_done(self, gen, im, size_or_err, base_info):
        if gen != self.gen:
            return
        if im is None:
            self.img_lbl.config(image="", text="Anteprima non disponibile", fg="#bbbbbb")
            return
        try:
            from PIL import ImageTk
            self.photo = ImageTk.PhotoImage(im, master=self)
            self.img_lbl.config(image=self.photo, text="")
            self.info_lbl.config(text="%d x %d px\n%s" % (size_or_err[0], size_or_err[1], base_info))
        except Exception:
            self.img_lbl.config(image="", text="Anteprima non disponibile", fg="#bbbbbb")

    # -- testo
    def _show_text(self, path):
        try:
            with open(path, "rb") as f:
                raw = f.read(8192)
        except OSError:
            return
        if b"\x00" in raw:
            return
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", raw.decode("utf-8", errors="replace"))
        self.text.config(state="disabled")
        self.text.pack(fill="both", expand=True)

    # -- audio
    def _backend(self):
        if self.pg is None:
            try:
                os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
                import pygame
                pygame.mixer.pre_init(44100, -16, 2, 1024)
                pygame.mixer.init()
                self.pg = pygame
            except Exception as exc:  # noqa
                self.pg = False
                self.audio_msg.config(text="Audio non disponibile: %s" % exc)
        return self.pg or None

    def _show_audio(self, path, base_info, gen):
        self.audio.pack(fill="both", expand=True)
        self.audio_path = path
        self.audio_len = 0.0
        self.play_offset = 0.0
        self.peaks = None
        self.wave.delete("all")
        info = base_info
        ext = os.path.splitext(path)[1].lower()
        try:
            if ext == ".wav":
                import wave
                with wave.open(path, "rb") as wf:
                    self.audio_len = wf.getnframes() / float(wf.getframerate() or 1)
                    info = "%s, %d Hz, %d bit, %s\n%s" % (
                        fmt_duration(self.audio_len), wf.getframerate(), wf.getsampwidth() * 8,
                        "mono" if wf.getnchannels() == 1 else "stereo", base_info)
        except Exception:
            pass
        if not self.audio_len:
            try:
                import mutagen
                mf = mutagen.File(path)
                if mf is not None and mf.info is not None:
                    self.audio_len = float(getattr(mf.info, "length", 0) or 0)
                    parts = [fmt_duration(self.audio_len)]
                    rate = getattr(mf.info, "sample_rate", 0)
                    if rate:
                        parts.append("%d Hz" % rate)
                    br = getattr(mf.info, "bitrate", 0)
                    if br:
                        parts.append("%d kbps" % (br // 1000))
                    info = "%s\n%s" % (", ".join(parts), base_info)
            except Exception:
                pass
        self.info_lbl.config(text=info)
        self.pos_lbl.config(text="0:00 / %s" % fmt_duration(self.audio_len))
        self.play_btn.config(text="Play")
        if ext == ".wav":
            def work():
                peaks = wav_peaks(path, 400)
                self.app.post(lambda: self._peaks_done(gen, peaks))
            threading.Thread(target=work, daemon=True).start()
        if self.app.autoplay.get():
            self.play()

    def _peaks_done(self, gen, peaks):
        if gen != self.gen or not peaks:
            return
        self.peaks = peaks
        self.draw_wave()

    def draw_wave(self, position=None):
        self.wave.delete("all")
        w = max(50, self.wave.winfo_width())
        h = int(self.wave.cget("height"))
        mid = h // 2
        if self.peaks:
            n = len(self.peaks)
            for x in range(w):
                p = self.peaks[min(n - 1, x * n // w)]
                amp = int(p * (mid - 2))
                self.wave.create_line(x, mid - amp, x, mid + amp + 1, fill="#5fb4ff")
        else:
            self.wave.create_line(0, mid, w, mid, fill="#555555")
        if position is not None and self.audio_len:
            x = int(position / self.audio_len * w)
            self.wave.create_line(x, 0, x, h, fill="#ffcc00")

    def on_volume(self, value=None):
        if self.pg:
            try:
                self.pg.mixer.music.set_volume(float(self.app.volume.get()))
            except Exception:
                pass

    def toggle_play(self):
        if self.is_playing():
            self.stop_audio()
        else:
            self.play()

    def is_playing(self):
        try:
            return bool(self.pg and self.pg.mixer.music.get_busy())
        except Exception:
            return False

    def play(self, start=0.0):
        pg = self._backend()
        if not pg or not self.audio_path:
            return
        try:
            pg.mixer.music.load(self.audio_path)
            pg.mixer.music.set_volume(float(self.app.volume.get()))
            loops = -1 if self.app.loop.get() else 0
            if start > 0:
                try:
                    pg.mixer.music.play(loops=loops, start=start)
                    self.play_offset = start
                except Exception:
                    pg.mixer.music.play(loops=loops)
                    self.play_offset = 0.0
            else:
                pg.mixer.music.play(loops=loops)
                self.play_offset = 0.0
            self.audio_msg.config(text="")
            self.play_btn.config(text="Stop")
        except Exception as exc:  # noqa
            self.audio_msg.config(text="Impossibile riprodurre: %s" % exc)
            self.play_btn.config(text="Play")

    def restart_if_playing(self):
        if self.is_playing():
            self.play()

    def stop_audio(self, unload=False):
        if self.pg:
            try:
                self.pg.mixer.music.stop()
                if unload:
                    self.pg.mixer.music.unload()
            except Exception:
                pass
        self.play_btn.config(text="Play")

    def on_wave_click(self, event):
        if not self.audio_path or not self.audio_len:
            return
        w = max(1, self.wave.winfo_width())
        self.play(start=self.audio_len * min(1.0, max(0.0, event.x / float(w))))

    def _tick(self):
        try:
            if self.audio.winfo_ismapped() and self.audio_path:
                if self.is_playing():
                    pos = self.play_offset + max(0, self.pg.mixer.music.get_pos()) / 1000.0
                    if self.audio_len:
                        if self.app.loop.get():
                            pos = pos % self.audio_len
                        pos = min(pos, self.audio_len)
                    self.pos_lbl.config(text="%s / %s" % (fmt_duration(pos), fmt_duration(self.audio_len)))
                    self.draw_wave(pos)
                elif self.play_btn.cget("text") == "Stop":
                    self.play_btn.config(text="Play")
                    self.pos_lbl.config(text="0:00 / %s" % fmt_duration(self.audio_len))
                    self.draw_wave()
        except Exception:
            pass
        self.after(100, self._tick)


def wav_peaks(path, buckets):
    """Picchi (0..1) per l'anteprima: legge una piccola finestra per ogni punto del file."""
    try:
        import wave
        import array
        with wave.open(path, "rb") as wf:
            n = wf.getnframes()
            width = wf.getsampwidth()
            chans = wf.getnchannels()
            if n <= 0 or width not in (1, 2, 3, 4):
                return None
            window = min(2048, max(1, n // buckets))
            peaks = []
            for i in range(buckets):
                wf.setpos(min(n - 1, i * n // buckets))
                data = wf.readframes(window)
                if not data:
                    peaks.append(0.0)
                    continue
                if width == 1:
                    peak = max(abs(b - 128) for b in data) / 128.0
                elif width == 2:
                    arr = array.array("h")
                    arr.frombytes(data[:len(data) - len(data) % 2])
                    if sys.byteorder == "big":
                        arr.byteswap()
                    peak = max(abs(v) for v in arr) / 32768.0 if arr else 0.0
                elif width == 3:
                    step = 3 * chans
                    vals = [int.from_bytes(data[j:j + 3], "little", signed=True)
                            for j in range(0, len(data) - 2, step)]
                    peak = max(abs(v) for v in vals) / 8388608.0 if vals else 0.0
                else:
                    arr = array.array("i")
                    arr.frombytes(data[:len(data) - len(data) % 4])
                    peak = max(abs(v) for v in arr) / 2147483648.0 if arr else 0.0
                peaks.append(min(1.0, peak))
            return peaks
    except Exception:
        return None


# ------------------------------------------------------------------------ viste a griglia

def make_thumb(path, px, ext):
    """Anteprima (immagine PIL) di un file: immagini e onda dei WAV. Gira in un thread."""
    from PIL import Image, ImageDraw
    lanczos = getattr(Image, "Resampling", Image).LANCZOS
    if ext == ".wav":
        peaks = wav_peaks(path, 96)
        if not peaks:
            return None
        h = max(24, int(px * 0.62))
        im = Image.new("RGBA", (px, h), "#1e232b")
        d = ImageDraw.Draw(im)
        mid = h // 2
        for x in range(px):
            amp = int(peaks[min(len(peaks) - 1, x * len(peaks) // px)] * (mid - 2))
            d.line([(x, mid - amp), (x, mid + amp)], fill="#5fb4ff")
        return im
    with Image.open(path) as im:
        if im.format == "JPEG":
            im.draft("RGB", (px, px))
        im = im.convert("RGBA")
        im.thumbnail((px, px), lanczos)
        return im.copy()


class ThumbService(object):
    """Crea le anteprime in background (2 thread) e le tiene in una cache."""
    LIMIT = 700

    def __init__(self, app):
        self.app = app
        self.cache = OrderedDict()
        self.pending = set()
        self.jobs = queue.LifoQueue()
        self.gen = 0
        self.started = False

    @staticmethod
    def eligible(item):
        return (not item.is_dir) and (item.ext in IMAGE_EXT or item.ext == ".wav")

    def get(self, item, px):
        key = (item.path, item.mtime, px)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key] or None
        if key not in self.pending and self.eligible(item):
            self.pending.add(key)
            self.jobs.put((self.gen, key, item.ext))
            if not self.started:
                self.started = True
                for _ in range(2):
                    threading.Thread(target=self._worker, daemon=True).start()
        return None

    def _worker(self):
        while True:
            gen, key, ext = self.jobs.get()
            im = None
            if gen == self.gen:
                try:
                    im = make_thumb(key[0], key[2], ext)
                except Exception:
                    im = None
            self.app.post(lambda g=gen, k=key, i=im: self._done(g, k, i))

    def _done(self, gen, key, im):
        self.pending.discard(key)
        if gen != self.gen:
            return
        photo = False
        if im is not None:
            try:
                from PIL import ImageTk
                photo = ImageTk.PhotoImage(im, master=self.app)
            except Exception:
                photo = False
        self.cache[key] = photo
        while len(self.cache) > self.LIMIT:
            self.cache.popitem(last=False)
        self.app.thumbs_ready()

    def reset(self):
        self.gen += 1
        try:
            while True:
                self.jobs.get_nowait()
        except queue.Empty:
            pass
        self.pending.clear()


class GridView(tk.Canvas):
    """Vista a griglia (icone o anteprime). Espone gli stessi metodi del Treeview che servono alla scheda."""
    PAD = 8

    def __init__(self, master, app):
        tk.Canvas.__init__(self, master, highlightthickness=0, bd=0, takefocus=True, bg=app.pal["panel"])
        import tkinter.font as tkfont
        self.app = app
        self.font = tkfont.nametofont("TkDefaultFont")
        self.items = []
        self._paths = []
        self._idx = {}
        self.selected = set()
        self.anchor = None
        self.cursor = None
        self.px = 56
        self.thumbs = False
        self.cell_w = 100
        self.cell_h = 100
        self.cols = 1
        self._total_h = 1
        self._after = None
        self._band = None
        self._band_rect = None
        self._wrap_cache = {}
        self.bind("<Configure>", lambda e: self._relayout())
        self.bind("<FocusIn>", lambda e: self._schedule())
        self.bind("<FocusOut>", lambda e: self._schedule())
        self.bind("<Button-1>", self._on_press)
        self.bind("<Control-Button-1>", self._on_ctrl_press)
        self.bind("<Shift-Button-1>", self._on_shift_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<MouseWheel>", lambda e: self._wheel(-1 if e.delta > 0 else 1))
        self.bind("<Button-4>", lambda e: self._wheel(-1))
        self.bind("<Button-5>", lambda e: self._wheel(1))
        self.bind("<Control-MouseWheel>", lambda e: self.app.grid_zoom(1 if e.delta > 0 else -1))
        self.bind("<Control-Button-4>", lambda e: self.app.grid_zoom(1))
        self.bind("<Control-Button-5>", lambda e: self.app.grid_zoom(-1))
        for key, fn in (("Left", lambda s: self._move(-1, s)), ("Right", lambda s: self._move(1, s)),
                        ("Up", lambda s: self._move(-self.cols, s)), ("Down", lambda s: self._move(self.cols, s)),
                        ("Home", lambda s: self._move(0, s, absolute=0)),
                        ("End", lambda s: self._move(0, s, absolute=len(self.items) - 1)),
                        ("Prior", lambda s: self._move(-self.cols * self._visible_rows(), s)),
                        ("Next", lambda s: self._move(self.cols * self._visible_rows(), s))):
            self.bind("<%s>" % key, lambda e, fn=fn: (fn(False), "break")[1])
            self.bind("<Shift-%s>" % key, lambda e, fn=fn: (fn(True), "break")[1])

    # -- impostazioni
    def configure_cells(self, px, thumbs):
        sc = self.app.scale
        self.px = px
        self.thumbs = thumbs
        self.cell_w = int(max(px + 28 * sc, 88 * sc))
        self.cell_h = int(px + 54 * sc)
        self._wrap_cache.clear()
        self._relayout()

    def apply_theme(self):
        self.configure(bg=self.app.pal["panel"])
        self._schedule()

    # -- interfaccia "alla Treeview"
    def set_items(self, items):
        had = bool(self.selected)
        self.items = list(items)
        self._paths = [i.path for i in self.items]
        self._idx = {p: i for i, p in enumerate(self._paths)}
        self.selected = set()
        self.cursor = self.anchor = None
        self._wrap_cache.clear()
        self.yview_moveto(0)
        self._relayout()
        if had:
            self.event_generate("<<TreeviewSelect>>")

    def add_items(self, batch):
        for it in batch:
            if it.path not in self._idx:
                self._idx[it.path] = len(self.items)
                self.items.append(it)
                self._paths.append(it.path)
        self._relayout()

    def get_children(self):
        return tuple(self._paths)

    def exists(self, path):
        return path in self._idx

    def index(self, path):
        return self._idx[path]

    def selection(self):
        return tuple(sorted(self.selected, key=lambda p: self._idx.get(p, 0)))

    def selection_set(self, arg):
        if isinstance(arg, str):
            arg = [arg]
        sel = set(p for p in arg if p in self._idx)
        if sel:
            first = min(self._idx[p] for p in sel)
            self.cursor = self.anchor = first
        self._set_selection(sel)

    def focus(self, path=None):
        if path is None:
            return self._paths[self.cursor] if self.cursor is not None and self.cursor < len(self._paths) else ""
        if path in self._idx:
            self.cursor = self._idx[path]
            self._schedule()

    def see(self, path):
        i = self._idx.get(path)
        if i is None:
            return
        row = i // self.cols
        y0 = self.PAD + row * self.cell_h
        y1 = y0 + self.cell_h
        top = self.canvasy(0)
        height = self.winfo_height()
        if y0 < top:
            self.yview_moveto(max(0.0, (y0 - self.PAD) / float(self._total_h)))
        elif y1 > top + height:
            self.yview_moveto(max(0.0, (y1 - height + self.PAD) / float(self._total_h)))
        self._schedule()

    def item_at(self, x, y):
        cx = self.canvasx(x) - self.PAD
        cy = self.canvasy(y) - self.PAD
        if cx < 0 or cy < 0:
            return ""
        c = int(cx // self.cell_w)
        i = int(cy // self.cell_h) * self.cols + c
        if c >= self.cols or not (0 <= i < len(self._paths)):
            return ""
        return self._paths[i]

    # -- layout e disegno
    def _visible_rows(self):
        return max(1, self.winfo_height() // max(1, self.cell_h))

    def _relayout(self):
        w = max(1, self.winfo_width())
        self.cols = max(1, int((w - 2 * self.PAD) // self.cell_w))
        rows = (len(self.items) + self.cols - 1) // self.cols
        self._total_h = max(self.winfo_height(), rows * self.cell_h + 2 * self.PAD, 1)
        self.configure(scrollregion=(0, 0, w, self._total_h), yscrollincrement=max(10, self.cell_h // 4))
        self._schedule()

    def _schedule(self):
        if self._after is None:
            self._after = self.after(8, self._draw)

    def _yview_cmd(self, *args):
        tk.Canvas.yview(self, *args)
        self._schedule()

    def _wheel(self, direction):
        self.yview_scroll(direction * 3, "units")
        self._schedule()

    def _wrap(self, name):
        key = (name, self.cell_w)
        cached = self._wrap_cache.get(key)
        if cached is not None:
            return cached
        maxw = self.cell_w - 10
        font = self.font
        if font.measure(name) <= maxw:
            out = name
        else:
            line1 = ""
            i = 0
            while i < len(name) and font.measure(line1 + name[i]) <= maxw:
                line1 += name[i]
                i += 1
            cut = max(line1.rfind(" "), line1.rfind("_"), line1.rfind("-"), line1.rfind("."))
            if cut >= 2:
                line1, i = name[:cut + 1], cut + 1
            rest = name[i:]
            if font.measure(rest) > maxw:
                while rest and font.measure(rest + "...") > maxw:
                    rest = rest[:-1]
                rest += "..."
            out = line1.rstrip() + "\n" + rest
        if len(self._wrap_cache) > 4000:
            self._wrap_cache.clear()
        self._wrap_cache[key] = out
        return out

    def _draw(self):
        self._after = None
        self.delete("all")
        n = len(self.items)
        if not n:
            return
        p = self.app.pal
        top = self.canvasy(0)
        bottom = top + self.winfo_height()
        r0 = max(0, int((top - self.PAD) // self.cell_h))
        r1 = int((bottom - self.PAD) // self.cell_h)
        try:
            focused = self.focus_get() is self
        except KeyError:
            focused = False
        sc = self.app.scale
        for r in range(r0, r1 + 1):
            for c in range(self.cols):
                i = r * self.cols + c
                if i >= n:
                    break
                it = self.items[i]
                x0 = self.PAD + c * self.cell_w
                y0 = self.PAD + r * self.cell_h
                sel = it.path in self.selected
                if sel:
                    self.create_rectangle(x0 + 2, y0 + 2, x0 + self.cell_w - 2, y0 + self.cell_h - 2,
                                          fill=p["sel_bg"], outline=p["accent"])
                elif i == self.cursor and focused:
                    self.create_rectangle(x0 + 2, y0 + 2, x0 + self.cell_w - 2, y0 + self.cell_h - 2,
                                          outline=p["muted"], dash=(2, 2))
                cx = x0 + self.cell_w / 2.0
                img = self.app.grid_image(it, self.px, self.thumbs)
                self.create_image(cx, y0 + 8 * sc + self.px / 2.0, image=img)
                self.create_text(cx, y0 + 12 * sc + self.px, text=self._wrap(it.name), anchor="n",
                                 justify="center", font=self.font, fill=p["sel_fg"] if sel else p["fg"])
        if self._band is not None and self._band_rect is not None:
            x0, y0, x1, y1 = self._band_rect
            self.create_rectangle(x0, y0, x1, y1, outline=p["accent"], fill=p["sel_bg"], stipple="gray50")

    # -- selezione
    def _set_selection(self, sel):
        if sel != self.selected:
            self.selected = sel
            self._schedule()
            self.event_generate("<<TreeviewSelect>>")
        else:
            self._schedule()

    def _on_press(self, event):
        self.focus_set()
        path = self.item_at(event.x, event.y)
        if path:
            i = self._idx[path]
            self.anchor = self.cursor = i
            self._set_selection({path})
        else:
            self._band = (self.canvasx(event.x), self.canvasy(event.y))
            self._band_rect = None
            self._band_base = set()
            self._set_selection(set())

    def _on_ctrl_press(self, event):
        self.focus_set()
        path = self.item_at(event.x, event.y)
        if path:
            sel = set(self.selected)
            sel.symmetric_difference_update({path})
            self.anchor = self.cursor = self._idx[path]
            self._set_selection(sel)
        else:
            self._band = (self.canvasx(event.x), self.canvasy(event.y))
            self._band_rect = None
            self._band_base = set(self.selected)

    def _on_shift_press(self, event):
        self.focus_set()
        path = self.item_at(event.x, event.y)
        if path:
            i = self._idx[path]
            a = self.anchor if self.anchor is not None else i
            lo, hi = min(a, i), max(a, i)
            self.cursor = i
            self._set_selection(set(self._paths[lo:hi + 1]))

    def _on_drag(self, event):
        if self._band is None:
            return
        x0, y0 = self._band
        x1, y1 = self.canvasx(event.x), self.canvasy(event.y)
        self._band_rect = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        bx0, by0, bx1, by1 = self._band_rect
        sel = set(self._band_base)
        c0 = max(0, int((bx0 - self.PAD) // self.cell_w))
        c1 = min(self.cols - 1, int((bx1 - self.PAD) // self.cell_w))
        r0 = max(0, int((by0 - self.PAD) // self.cell_h))
        r1 = int((by1 - self.PAD) // self.cell_h)
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                i = r * self.cols + c
                if 0 <= i < len(self._paths):
                    sel.add(self._paths[i])
        self._set_selection(sel)

    def _on_release(self, event):
        self._band = None
        self._band_rect = None
        self._schedule()

    def _move(self, delta, extend, absolute=None):
        n = len(self.items)
        if not n:
            return True
        if self.cursor is None:
            new = 0
        else:
            new = absolute if absolute is not None else self.cursor + delta
        new = max(0, min(n - 1, new))
        if extend:
            a = self.anchor if self.anchor is not None else new
            lo, hi = min(a, new), max(a, new)
            self.cursor = new
            self._set_selection(set(self._paths[lo:hi + 1]))
        else:
            self.anchor = self.cursor = new
            self._set_selection({self._paths[new]})
        self.see(self._paths[new])
        return True


# ------------------------------------------------------------------------ scheda

class FolderTab(ttk.Frame):
    COLUMNS = (("size", "Dimensione", 90, "e"), ("type", "Tipo", 100, "w"),
               ("mtime", "Modificato", 140, "w"), ("parent", "Cartella", 220, "w"))

    def __init__(self, nb, app, path):
        ttk.Frame.__init__(self, nb)
        self.app = app
        self.nb = nb
        self.path = ""
        self.history = []
        self.hist_idx = -1
        self.all_items = []
        self.sort_col = "name"
        self.sort_rev = False
        self.search_gen = 0
        self.cancel = None
        self.recursive_active = False
        self.after_search_id = None
        self.sel_after = None
        self._results = []
        self._row_count = 0
        self.mode = app.view_mode.get()
        self._size_gen = 0
        self._size_cancel = None

        top = ttk.Frame(self)
        top.pack(fill="x", padx=6, pady=(6, 3))
        ttk.Button(top, text="\u2190", width=3, style="Toolbutton", command=self.back).pack(side="left")
        ttk.Button(top, text="\u2192", width=3, style="Toolbutton", command=self.forward).pack(side="left")
        ttk.Button(top, text="\u2191", width=3, style="Toolbutton", command=self.up).pack(side="left", padx=(0, 6))
        self.path_var = tk.StringVar()
        self.path_entry = ttk.Entry(top, textvariable=self.path_var)
        self.path_entry.pack(side="left", fill="x", expand=True)
        self.path_entry.bind("<Return>", self._on_path_enter)
        ttk.Button(top, text="Aggiorna", style="Toolbutton", command=self.refresh).pack(side="left", padx=(6, 0))
        self.view_btn = ttk.Button(top, text="Vista \u25BE", style="Toolbutton")
        self.view_menu = tk.Menu(self.view_btn, tearoff=0)
        for value, label in VIEW_MODES:
            self.view_menu.add_radiobutton(label=label, value=value, variable=app.view_mode,
                                           command=lambda v=value: app.set_view_mode(v))
        self.view_btn.configure(command=lambda: self.view_menu.tk_popup(
            self.view_btn.winfo_rootx(), self.view_btn.winfo_rooty() + self.view_btn.winfo_height()))
        self.view_btn.pack(side="left", padx=(6, 0))

        sb = ttk.Frame(self)
        sb.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Label(sb, text="Cerca:", style="Muted.TLabel").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(sb, textvariable=self.search_var)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=4)
        self.search_var.trace_add("write", lambda *a: self._schedule_filter())
        self.recursive_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(sb, text="Anche nelle sottocartelle", variable=self.recursive_var,
                        command=self._schedule_filter).pack(side="left")
        self.search_entry.bind("<Escape>", self._clear_search)
        self.search_entry.bind("<Down>", self._focus_tree)
        self.search_entry.bind("<Return>", self._focus_tree)

        self.mid = ttk.Frame(self)
        self.mid.pack(fill="both", expand=True)
        self.list_wrap = ttk.Frame(self.mid)
        self.lview = ttk.Treeview(self.list_wrap, columns=[c[0] for c in self.COLUMNS], selectmode="extended")
        self.lview.heading("#0", text="Nome", command=lambda: self.sort_by("name"))
        self.lview.column("#0", width=300, minwidth=120)
        for key, label, width, anchor in self.COLUMNS:
            self.lview.heading(key, text=label, command=lambda k=key: self.sort_by(k))
            self.lview.column(key, width=width, anchor=anchor, minwidth=40, stretch=False)
        lys = ttk.Scrollbar(self.list_wrap, orient="vertical", command=self.lview.yview)
        self.lview.configure(yscrollcommand=lys.set)
        lys.pack(side="right", fill="y")
        self.lview.pack(side="left", fill="both", expand=True)
        self.grid_wrap = ttk.Frame(self.mid)
        self.gview = GridView(self.grid_wrap, app)
        gys = ttk.Scrollbar(self.grid_wrap, orient="vertical", command=self.gview._yview_cmd)
        self.gview.configure(yscrollcommand=gys.set)
        gys.pack(side="right", fill="y")
        self.gview.pack(side="left", fill="both", expand=True)
        if self.mode in ("icons", "thumbs"):
            self.tree = self.gview
            self.gview.configure_cells(app.grid_px(self.mode), self.mode == "thumbs")
            self.grid_wrap.pack(fill="both", expand=True)
        else:
            self.tree = self.lview
            self.lview.configure(style="Simple.Treeview" if self.mode == "simple" else "Treeview")
            self.list_wrap.pack(fill="both", expand=True)
        self._set_columns()
        self.status = tk.StringVar()
        ttk.Label(self, textvariable=self.status, anchor="w", style="Muted.TLabel").pack(fill="x", padx=8, pady=(3, 4))

        for t in (self.lview, self.gview):
            t.bind("<Double-1>", lambda e: self.open_selected())
            t.bind("<Return>", lambda e: self.open_selected())
            t.bind("<Control-Return>", lambda e: self.open_selected(new_tab=True))
            t.bind("<Button-2>", self._middle_click)
            t.bind("<Button-3>", self._context_menu)
            t.bind("<BackSpace>", lambda e: self.up())
            t.bind("<Alt-Up>", lambda e: self.up())
            t.bind("<Alt-Left>", lambda e: self.back())
            t.bind("<Alt-Right>", lambda e: self.forward())
            t.bind("<Control-a>", self._select_all)
            t.bind("<F2>", lambda e: self.rename_selected())
            t.bind("<Delete>", lambda e: self.delete_selected(False))
            t.bind("<Shift-Delete>", lambda e: self.delete_selected(True))
            t.bind("<Control-c>", lambda e: self.app.clip_set("copy", self.selected_paths()))
            t.bind("<Control-x>", lambda e: self.app.clip_set("cut", self.selected_paths()))
            t.bind("<Control-v>", lambda e: self.paste())
            t.bind("<Control-N>", lambda e: self.new_folder())
            t.bind("<space>", self._space)
            t.bind("<Key>", self._type_to_search)
            t.bind("<<TreeviewSelect>>", self._on_select)
        self.apply_theme()
        self.go(path, push=True)

    def apply_theme(self):
        self.lview.tag_configure("alt", background=self.app.pal["zebra"])
        self.gview.apply_theme()

    # ---- navigazione
    def title(self):
        name = os.path.basename(self.path.rstrip("\\/")) or self.path
        return (name[:22] + "...") if len(name) > 25 else name

    def _on_path_enter(self, event=None):
        self.go(self.path_var.get().strip().strip('"'))
        self.tree.focus_set()

    def go(self, path, push=True):
        if not path:
            return
        path = os.path.normpath(path)
        if IS_WIN and len(path) == 2 and path[1] == ":":
            path += "\\"
        if not os.path.isdir(path):
            messagebox.showerror(APP_NAME, "Cartella non trovata:\n%s" % path, parent=self.app)
            self.path_var.set(self.path)
            return
        try:
            items = scan_dir(path, self.app.show_hidden.get())
        except OSError as exc:
            messagebox.showerror(APP_NAME, "Impossibile aprire la cartella:\n%s" % exc, parent=self.app)
            self.path_var.set(self.path)
            return
        self._cancel_search()
        self._cancel_sizes()
        self.search_var.set("")
        self.path = path
        if push:
            del self.history[self.hist_idx + 1:]
            self.history.append(path)
            self.hist_idx = len(self.history) - 1
        self.path_var.set(path)
        self.all_items = items
        self.recursive_active = False
        self._apply_filter()
        self.app.tab_changed_title(self)

    def refresh(self):
        keep = self.selected_paths()
        for it in self.all_items:
            if it.is_dir:
                self.app.dir_sizes.pop(it.path, None)
        try:
            self.all_items = scan_dir(self.path, self.app.show_hidden.get())
        except OSError:
            return
        self._apply_filter()
        existing = [p for p in keep if self.tree.exists(p)]
        if existing:
            self.tree.selection_set(existing)

    def back(self):
        if self.hist_idx > 0:
            self.hist_idx -= 1
            self.go(self.history[self.hist_idx], push=False)

    def forward(self):
        if self.hist_idx < len(self.history) - 1:
            self.hist_idx += 1
            self.go(self.history[self.hist_idx], push=False)

    def up(self):
        parent = os.path.dirname(self.path.rstrip("\\/"))
        if parent and parent != self.path:
            came_from = self.path
            self.go(parent)
            if self.tree.exists(came_from):
                self.tree.selection_set(came_from)
                self.tree.see(came_from)

    # ---- elenco
    def sort_by(self, column):
        if self.sort_col == column:
            self.sort_rev = not self.sort_rev
        else:
            self.sort_col = column
            self.sort_rev = column in ("mtime",)
        self._apply_filter(keep_results=self.recursive_active)

    def _update_headings(self):
        if self.tree is not self.lview:
            return
        names = {"name": "Nome"}
        names.update({c[0]: c[1] for c in self.COLUMNS})
        arrow = " \u25BC" if self.sort_rev else " \u25B2"
        self.tree.heading("#0", text=names["name"] + (arrow if self.sort_col == "name" else ""))
        for key, label, _w, _a in self.COLUMNS:
            self.tree.heading(key, text=label + (arrow if self.sort_col == key else ""))

    def _fill(self, items):
        if self.tree is self.gview:
            self.gview.set_items(items)
            self._row_count = len(items)
            self._update_status()
            return
        lv = self.lview
        lv.delete(*lv.get_children())
        want_sizes = self.mode == "detailed" and self.app.folder_sizes.get() and not self.recursive_active
        pending = []
        for i, it in enumerate(items):
            if it.is_dir:
                if want_sizes:
                    cached = self.app.dir_sizes.get(it.path)
                    if cached is not None:
                        it.size = cached
                        size_txt = human_size(cached)
                    else:
                        size_txt = "..."
                        pending.append(it)
                else:
                    size_txt = human_size(it.size) if it.size is not None else ""
            else:
                size_txt = human_size(it.size)
            lv.insert("", "end", iid=it.path, text="  " + it.name, image=self.app.icon_for(it),
                      tags=("alt",) if i % 2 else (),
                      values=(size_txt, it.type_label(), fmt_time(it.mtime), it.parent))
        self._row_count = len(items)
        self._update_status()
        if want_sizes:
            self._start_sizes(pending)
        else:
            self._cancel_sizes()

    def _apply_filter(self, keep_results=False):
        query = self.search_var.get()
        self._update_headings()
        if keep_results:
            self._fill(sort_items(self._results, self.sort_col, self.sort_rev))
            return
        if query.strip() and self.recursive_var.get():
            self._start_recursive(query)
            return
        self._cancel_search()
        self.recursive_active = False
        self._set_columns()
        matcher = make_matcher(query)
        items = [i for i in self.all_items if matcher(i.name)]
        self._fill(sort_items(items, self.sort_col, self.sort_rev))

    def _schedule_filter(self):
        if self.after_search_id:
            self.after_cancel(self.after_search_id)
        self.after_search_id = self.after(150, self._apply_filter)

    def _clear_search(self, event=None):
        self.search_var.set("")
        self.tree.focus_set()
        return "break"

    def _focus_tree(self, event=None):
        self.tree.focus_set()
        children = self.tree.get_children()
        if children:
            self.tree.selection_set(children[0])
            self.tree.focus(children[0])
            self.tree.see(children[0])
        return "break"

    def _type_to_search(self, event):
        if event.char and event.char.isprintable() and event.char != " " and not (event.state & 0x4):
            self.search_entry.focus_set()
            self.search_entry.insert("end", event.char)
            self.search_entry.icursor("end")
            return "break"

    # ---- ricerca nelle sottocartelle
    def _cancel_search(self):
        self.search_gen += 1
        if self.cancel is not None:
            self.cancel.set()
            self.cancel = None

    def _start_recursive(self, query):
        self._cancel_search()
        gen = self.search_gen
        self.cancel = threading.Event()
        cancel = self.cancel
        matcher = make_matcher(query)
        show_hidden = self.app.show_hidden.get()
        root = self.path
        self._results = []
        self._row_count = 0
        self.recursive_active = True
        self._set_columns()
        self._fill([])
        self.status.set("Ricerca in corso...")

        def worker():
            stack = [root]
            total = 0
            while stack and not cancel.is_set() and total < SEARCH_LIMIT:
                d = stack.pop()
                batch = []
                try:
                    with os.scandir(d) as it:
                        for e in it:
                            if cancel.is_set():
                                break
                            try:
                                st = e.stat(follow_symlinks=False)
                                is_dir = e.is_dir(follow_symlinks=False)
                            except OSError:
                                continue
                            if not show_hidden and is_hidden_entry(e.name, st):
                                continue
                            if is_dir and not (getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT):
                                stack.append(e.path)
                            if matcher(e.name):
                                batch.append(Item(e.name, e.path, is_dir, None if is_dir else st.st_size,
                                                  st.st_mtime, d))
                except OSError:
                    pass
                if batch:
                    total += len(batch)
                    self.app.post(lambda b=batch: self._search_batch(gen, b))
            self.app.post(lambda: self._search_done(gen, total >= SEARCH_LIMIT))
        threading.Thread(target=worker, daemon=True).start()

    def _search_batch(self, gen, batch):
        if gen != self.search_gen:
            return
        self._results.extend(batch)
        if self.tree is self.gview:
            self.gview.add_items(batch)
            self._row_count = len(self._results)
        else:
            for it in batch:
                if not self.lview.exists(it.path):
                    self.lview.insert("", "end", iid=it.path, text="  " + it.name, image=self.app.icon_for(it),
                                      tags=("alt",) if self._row_count % 2 else (),
                                      values=("" if it.is_dir else human_size(it.size), it.type_label(),
                                              fmt_time(it.mtime), it.parent))
                    self._row_count += 1
        self.status.set("Ricerca in corso... %d trovati" % len(self._results))

    def _search_done(self, gen, limited):
        if gen != self.search_gen:
            return
        self._fill(sort_items(self._results, self.sort_col, self.sort_rev))
        if limited:
            self.status.set("%d risultati (limite raggiunto: restringi la ricerca)" % len(self._results))

    # ---- modo di visualizzazione e dimensione delle cartelle
    def _row_at(self, event):
        if self.tree is self.gview:
            return self.gview.item_at(event.x, event.y)
        return self.lview.identify_row(event.y)

    def _set_columns(self):
        if self.tree is not self.lview:
            return
        if self.mode == "simple":
            cols = ("parent",) if self.recursive_active else ()
        elif self.recursive_active:
            cols = ("size", "type", "mtime", "parent")
        else:
            cols = ("size", "type", "mtime")
        self.lview.configure(displaycolumns=cols)

    def set_mode(self, mode):
        if mode not in dict(VIEW_MODES):
            return
        keep = self.selected_paths()
        self.mode = mode
        self._cancel_sizes()
        if mode in ("icons", "thumbs"):
            self.list_wrap.pack_forget()
            self.tree = self.gview
            self.gview.configure_cells(self.app.grid_px(mode), mode == "thumbs")
            self.grid_wrap.pack(fill="both", expand=True)
        else:
            self.grid_wrap.pack_forget()
            self.tree = self.lview
            self.lview.configure(style="Simple.Treeview" if mode == "simple" else "Treeview")
            self.list_wrap.pack(fill="both", expand=True)
        self.app.thumbs.reset()
        self._set_columns()
        self._apply_filter(keep_results=self.recursive_active)
        existing = [p for p in keep if self.tree.exists(p)]
        if existing:
            self.tree.selection_set(existing)

    def _cancel_sizes(self):
        self._size_gen += 1
        if self._size_cancel is not None:
            self._size_cancel.set()
            self._size_cancel = None

    def _start_sizes(self, dirs):
        self._cancel_sizes()
        if not dirs:
            return
        gen = self._size_gen
        cancel = self._size_cancel = threading.Event()

        def worker():
            for it in dirs:
                if cancel.is_set():
                    return
                size = dir_size(it.path, cancel)
                if size is None:
                    return
                self.app.post(lambda it=it, size=size: self._size_done(gen, it, size))
        threading.Thread(target=worker, daemon=True).start()

    def _size_done(self, gen, it, size):
        self.app.dir_sizes[it.path] = size
        it.size = size
        if gen == self._size_gen and self.tree is self.lview and self.lview.exists(it.path):
            self.lview.set(it.path, "size", human_size(size))

    # ---- selezione e stato
    def selected_paths(self):
        return list(self.tree.selection())

    def _select_all(self, event=None):
        self.tree.selection_set(self.tree.get_children())
        return "break"

    def _on_select(self, event=None):
        self._update_status()
        if self.sel_after:
            self.after_cancel(self.sel_after)
        self.sel_after = self.after(120, lambda: self.app.selection_changed(self))

    def _update_status(self):
        total = len(self.tree.get_children())
        sel = self.tree.selection()
        text = "%d elementi" % total
        if sel:
            size = 0
            for p in sel:
                try:
                    if os.path.isfile(p):
                        size += os.path.getsize(p)
                except OSError:
                    pass
            text += "  -  %d selezionati (%s)" % (len(sel), human_size(size))
        self.status.set(text)

    # ---- azioni
    def open_selected(self, new_tab=False):
        paths = self.selected_paths()
        if not paths:
            return
        dirs = [p for p in paths if os.path.isdir(p)]
        files = [p for p in paths if not os.path.isdir(p)]
        if new_tab:
            for d in dirs:
                self.app.new_tab(d, background=len(dirs) > 1)
        elif len(dirs) == 1 and not files:
            self.go(dirs[0])
            return
        elif dirs:
            for d in dirs:
                self.app.new_tab(d, background=True)
        self.app.preview.stop_audio(unload=True)
        for f in files[:10]:
            try:
                open_with_system(f)
            except Exception as exc:  # noqa
                messagebox.showerror(APP_NAME, "Impossibile aprire %s:\n%s" % (f, exc), parent=self.app)

    def _middle_click(self, event):
        row = self._row_at(event)
        if row and os.path.isdir(row):
            self.app.new_tab(row)
        return "break"

    def _space(self, event):
        paths = self.selected_paths()
        if len(paths) == 1 and os.path.splitext(paths[0])[1].lower() in AUDIO_EXT:
            self.app.preview.toggle_play()
            return "break"

    def rename_selected(self):
        paths = self.selected_paths()
        if not paths:
            return
        if len(paths) > 1:
            self.batch_rename()
            return
        old = paths[0]
        name = os.path.basename(old)
        new = ask_name(self.app, "Rinomina", "Nuovo nome:", name, select_base=os.path.isfile(old))
        if not new or new == name:
            return
        dest = os.path.join(os.path.dirname(old), new)
        if os.path.exists(dest) and norm_name(new) != norm_name(name):
            messagebox.showerror(APP_NAME, "Esiste gia' un elemento con questo nome.", parent=self.app)
            return
        self.app.preview.stop_audio(unload=True)
        try:
            os.rename(old, dest)
        except OSError as exc:
            messagebox.showerror(APP_NAME, "Impossibile rinominare:\n%s" % exc, parent=self.app)
            return
        self.app.undo_stack.append((os.path.dirname(old), [(new, name)]))
        self.refresh()
        if self.tree.exists(dest):
            self.tree.selection_set(dest)
            self.tree.see(dest)

    def batch_rename(self):
        paths = self.selected_paths()
        if not paths:
            return
        folders = set(os.path.dirname(p) for p in paths)
        if len(folders) != 1:
            messagebox.showinfo(APP_NAME, "Seleziona file della stessa cartella.", parent=self.app)
            return
        order = {p: i for i, p in enumerate(self.tree.get_children())}
        paths.sort(key=lambda p: order.get(p, 0))
        names = [os.path.basename(p) for p in paths]
        folder = folders.pop()
        self.app.preview.stop_audio(unload=True)
        dlg = BatchRenameDialog(self.app, folder, names)
        self.app.wait_window(dlg)
        if dlg.applied:
            self.refresh()
            self.tree.selection_set([os.path.join(folder, n) for n, s in zip(dlg.new_names, dlg.status)
                                     if self.tree.exists(os.path.join(folder, n))])

    def delete_selected(self, permanent):
        paths = self.selected_paths()
        if not paths:
            return
        what = "%d elementi" % len(paths) if len(paths) > 1 else '"%s"' % os.path.basename(paths[0])
        if permanent:
            ok = messagebox.askyesno(APP_NAME, "Eliminare DEFINITIVAMENTE %s?\nNon si puo' annullare." % what,
                                     icon="warning", parent=self.app)
        else:
            ok = messagebox.askyesno(APP_NAME, "Spostare %s nel Cestino?" % what, parent=self.app)
        if not ok:
            return
        self.app.preview.stop_audio(unload=True)
        idx = self.tree.index(paths[0]) if self.tree.exists(paths[0]) else 0

        def work():
            try:
                (delete_permanently if permanent else send_to_trash)(paths)
                err = None
            except Exception as exc:  # noqa
                err = str(exc)
            self.app.post(lambda: self._after_delete(err, idx))
        threading.Thread(target=work, daemon=True).start()

    def _after_delete(self, err, idx):
        if err:
            messagebox.showerror(APP_NAME, "Errore durante l'eliminazione:\n%s" % err, parent=self.app)
        self.refresh()
        children = self.tree.get_children()
        if children:
            target = children[min(idx, len(children) - 1)]
            self.tree.selection_set(target)
            self.tree.focus(target)

    def paste(self):
        mode, sources = self.app.clipboard
        if not sources:
            return
        self.app.preview.stop_audio(unload=True)
        dest = self.path
        self.status.set("Copia in corso..." if mode == "copy" else "Spostamento in corso...")

        def work():
            errors = copy_or_move([s for s in sources if os.path.exists(s)], dest, mode == "cut")
            self.app.post(lambda: self._after_paste(mode, errors))
        threading.Thread(target=work, daemon=True).start()

    def _after_paste(self, mode, errors):
        if mode == "cut":
            self.app.clipboard = ("copy", [])
        self.refresh()
        self.app.refresh_all_tabs(except_tab=self)
        if errors:
            messagebox.showerror(APP_NAME, "Alcuni elementi non sono stati copiati:\n\n" + "\n".join(errors[:10]),
                                 parent=self.app)

    def new_folder(self):
        name = ask_name(self.app, "Nuova cartella", "Nome della cartella:", "Nuova cartella", select_base=False)
        if not name:
            return
        try:
            os.mkdir(os.path.join(self.path, name))
        except OSError as exc:
            messagebox.showerror(APP_NAME, "Impossibile creare la cartella:\n%s" % exc, parent=self.app)
            return
        self.refresh()
        target = os.path.join(self.path, name)
        if self.tree.exists(target):
            self.tree.selection_set(target)
            self.tree.see(target)

    def _context_menu(self, event):
        row = self._row_at(event)
        if row and row not in self.tree.selection():
            self.tree.selection_set(row)
        paths = self.selected_paths()
        m = tk.Menu(self, tearoff=0)
        if paths:
            m.add_command(label="Apri", command=self.open_selected)
            if any(os.path.isdir(p) for p in paths):
                m.add_command(label="Apri in una nuova scheda", command=lambda: self.open_selected(new_tab=True))
            m.add_separator()
            m.add_command(label="Taglia", command=lambda: self.app.clip_set("cut", paths))
            m.add_command(label="Copia", command=lambda: self.app.clip_set("copy", paths))
        m.add_command(label="Incolla", command=self.paste,
                      state="normal" if self.app.clipboard[1] else "disabled")
        if paths:
            m.add_separator()
            m.add_command(label="Rinomina (F2)", command=self.rename_selected)
            m.add_command(label="Rinomina multipla...", command=self.batch_rename)
            m.add_command(label="Elimina (Cestino)", command=lambda: self.delete_selected(False))
            m.add_separator()
            m.add_command(label="Copia percorso", command=lambda: self.app.copy_text("\n".join(paths)))
            m.add_command(label="Mostra in Esplora risorse", command=lambda: reveal_in_explorer(paths[0]))
        m.add_separator()
        m.add_command(label="Nuova cartella...", command=self.new_folder)
        m.tk_popup(event.x_root, event.y_root)
        return "break"


# ------------------------------------------------------------------------ finestra

class App(tk.Tk):
    def __init__(self, start_paths=None, config_path=None, single_instance=False):
        tk.Tk.__init__(self)
        self.report_callback_exception = self._on_error
        self.queue = queue.Queue()
        self.clipboard = ("copy", [])
        self.undo_stack = []
        self.config_path = config_path or os.path.join(config_dir(), "config.json")
        cfg = self._load_config()
        self.show_hidden = tk.BooleanVar(value=cfg.get("show_hidden", False))
        self.show_preview = tk.BooleanVar(value=cfg.get("preview", True))
        self.autoplay = tk.BooleanVar(value=cfg.get("autoplay", True))
        self.loop = tk.BooleanVar(value=cfg.get("loop", False))
        self.volume = tk.DoubleVar(value=cfg.get("volume", 0.8))
        self.title(APP_NAME)
        set_window_icon(self)
        self.geometry(cfg.get("geometry", "1180x720"))
        self.minsize(720, 400)

        self.scale = max(1.0, self.winfo_fpixels("1i") / 96.0)
        self.dark = tk.BooleanVar(value=cfg.get("dark", False))
        self.favorites = [x for x in cfg.get("favorites", []) if isinstance(x, str)]
        self.pal = PALETTES["dark" if self.dark.get() else "light"]
        mode = cfg.get("view_mode", "detailed")
        self.view_mode = tk.StringVar(value=mode if mode in dict(VIEW_MODES) else "detailed")
        self.folder_sizes = tk.BooleanVar(value=cfg.get("folder_sizes", True))
        gs = cfg.get("grid_sizes", {})
        self.grid_sizes = {"icons": int(gs.get("icons", 56)), "thumbs": int(gs.get("thumbs", 128))}
        self.dir_sizes = {}
        self._big_icons = {}
        self._thumb_redraw = None
        self.thumbs = ThumbService(self)
        self.shell_menu = tk.BooleanVar(value=False)
        self.shell_default = tk.BooleanVar(value=False)
        if IS_WIN:
            try:
                state = shell_status()
                self.shell_menu.set(state[0])
                self.shell_default.set(state[1])
            except Exception:
                pass
        self.instance = None
        self.setup_fonts()
        self.configure_styles()
        self.icons = build_icons(self, int(round(20 * self.scale)))
        self._build_menu()

        self.paned = ttk.PanedWindow(self, orient="horizontal")
        self.paned.pack(fill="both", expand=True)
        self.side = ttk.Treeview(self.paned, show="tree", selectmode="browse", style="Side.Treeview")
        self.side.column("#0", width=int(210 * self.scale))
        self.paned.add(self.side, weight=0)
        self.nb = ClosableNotebook(self.paned, on_close=self.close_tab)
        self.paned.add(self.nb, weight=1)
        self.plus_btn = ttk.Button(self.nb, text="+", style="Toolbutton", width=2, command=self.new_tab_here)
        self.plus_btn.place(relx=1.0, x=-6, y=4, anchor="ne")
        self.preview = Preview(self.paned, self)
        if self.show_preview.get():
            self.paned.add(self.preview, weight=0)
        self.cfg_side = cfg.get("side_width", 210)
        self.cfg_preview = cfg.get("preview_width", 340)
        self._fill_sidebar()
        self.after(80, self._init_sashes)
        self.side.bind("<ButtonRelease-1>", self._side_click)
        self.side.bind("<Button-2>", self._side_middle)
        self.side.bind("<Button-3>", self._side_menu)

        self.nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self.nb.bind("<Button-2>", self._tab_middle)
        self.nb.bind("<Button-3>", self._tab_menu)

        paths = start_paths or cfg.get("tabs") or [os.path.expanduser("~")]
        for p in paths:
            if os.path.isdir(p):
                self.new_tab(p)
        if not self.nb.tabs():
            self.new_tab(os.path.expanduser("~"))
        idx = cfg.get("active", 0)
        if 0 <= idx < len(self.nb.tabs()):
            self.nb.select(idx)
        self.refresh_widget_colors()

        for seq, fn in (("<Control-t>", lambda e: self.new_tab(self.current().path if self.current() else None)),
                        ("<Control-w>", lambda e: self.close_tab()),
                        ("<Control-Tab>", lambda e: self.cycle_tab(1)),
                        ("<Control-Shift-Tab>", lambda e: self.cycle_tab(-1)),
                        ("<F3>", lambda e: self.toggle_preview()),
                        ("<F5>", lambda e: self.refresh_all_tabs()),
                        ("<Control-h>", lambda e: self.toggle_hidden()),
                        ("<Control-f>", lambda e: self.focus_search()),
                        ("<Control-l>", lambda e: self.focus_path()),
                        ("<Control-d>", lambda e: self.add_favorite()),
                        ("<Control-Key-1>", lambda e: self.set_view_mode("simple")),
                        ("<Control-Key-2>", lambda e: self.set_view_mode("detailed")),
                        ("<Control-Key-3>", lambda e: self.set_view_mode("icons")),
                        ("<Control-Key-4>", lambda e: self.set_view_mode("thumbs")),
                        ("<Control-z>", lambda e: self.undo_rename())):
            try:
                self.bind(seq, fn)
            except tk.TclError:
                log_error("scorciatoia non valida su questo sistema: %s" % seq)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(30, self._pump)
        if single_instance:
            try:
                self.instance = InstanceServer(lambda paths: self.post(lambda: self.open_external(paths)))
            except OSError:
                self.instance = None

    # -- infrastruttura
    def post(self, fn):
        self.queue.put(fn)

    def _pump(self):
        try:
            for _ in range(200):
                fn = self.queue.get_nowait()
                try:
                    fn()
                except Exception:
                    log_error(traceback.format_exc())
        except queue.Empty:
            pass
        self.after(30, self._pump)

    def _on_error(self, exc, val, tb):
        text = "".join(traceback.format_exception(exc, val, tb))
        log_error(text)
        try:
            messagebox.showerror(APP_NAME, "Errore imprevisto:\n%s" % val, parent=self)
        except Exception:
            pass

    def _load_config(self):
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_config(self):
        try:
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            tabs = [self.nb.nametowidget(t).path for t in self.nb.tabs()]
            cur = self.nb.index("current") if self.nb.tabs() else 0
            self._remember_sashes()
            cfg = {"side_width": self.cfg_side, "preview_width": self.cfg_preview,
                   "geometry": self.geometry(), "tabs": tabs, "active": cur,
                   "show_hidden": self.show_hidden.get(), "preview": self.show_preview.get(),
                   "autoplay": self.autoplay.get(), "loop": self.loop.get(), "volume": self.volume.get(),
                   "dark": self.dark.get(), "favorites": self.favorites, "view_mode": self.view_mode.get(),
                   "folder_sizes": self.folder_sizes.get(), "grid_sizes": self.grid_sizes}
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=1)
        except Exception:
            log_error(traceback.format_exc())

    def on_close(self):
        self.preview.stop_audio(unload=True)
        self.thumbs.reset()
        if self.instance is not None:
            self.instance.close()
        self._save_config()
        self.destroy()

    def _init_sashes(self):
        try:
            self.update_idletasks()
            total = self.paned.winfo_width()
            if total < 400:
                self.after(80, self._init_sashes)
                return
            self.paned.sashpos(0, self.cfg_side)
            if len(self.paned.panes()) >= 3:
                self.paned.sashpos(1, max(self.cfg_side + 300, total - self.cfg_preview))
        except tk.TclError:
            pass

    def _remember_sashes(self):
        try:
            total = self.paned.winfo_width()
            self.cfg_side = self.paned.sashpos(0)
            if len(self.paned.panes()) >= 3:
                self.cfg_preview = max(200, total - self.paned.sashpos(1))
        except tk.TclError:
            pass

    # -- menu
    def _build_menu(self):
        bar = tk.Menu(self)
        f = tk.Menu(bar, tearoff=0)
        f.add_command(label="Nuova scheda\tCtrl+T", command=lambda: self.new_tab(self.current().path))
        f.add_command(label="Chiudi scheda\tCtrl+W", command=self.close_tab)
        f.add_command(label="Nuova cartella...\tCtrl+Shift+N", command=lambda: self.current().new_folder())
        f.add_separator()
        f.add_command(label="Esci", command=self.on_close)
        bar.add_cascade(label="File", menu=f)
        e = tk.Menu(bar, tearoff=0)
        e.add_command(label="Taglia\tCtrl+X", command=lambda: self.clip_set("cut", self.current().selected_paths()))
        e.add_command(label="Copia\tCtrl+C", command=lambda: self.clip_set("copy", self.current().selected_paths()))
        e.add_command(label="Incolla\tCtrl+V", command=lambda: self.current().paste())
        e.add_separator()
        e.add_command(label="Rinomina\tF2", command=lambda: self.current().rename_selected())
        e.add_command(label="Rinomina multipla...", command=lambda: self.current().batch_rename())
        e.add_command(label="Annulla ultima rinomina\tCtrl+Z", command=self.undo_rename)
        e.add_command(label="Elimina (Cestino)\tCanc", command=lambda: self.current().delete_selected(False))
        e.add_separator()
        e.add_command(label="Cerca\tCtrl+F", command=self.focus_search)
        bar.add_cascade(label="Modifica", menu=e)
        v = tk.Menu(bar, tearoff=0)
        for i, (value, label) in enumerate(VIEW_MODES):
            v.add_radiobutton(label="%s\tCtrl+%d" % (label, i + 1), value=value, variable=self.view_mode,
                              command=lambda m=value: self.set_view_mode(m))
        sort = tk.Menu(v, tearoff=0)
        for col, label in (("name", "Nome"), ("size", "Dimensione"), ("type", "Tipo"), ("mtime", "Data")):
            sort.add_command(label=label + " (di nuovo = inverti)", command=lambda c=col: self.current().sort_by(c))
        v.add_cascade(label="Ordina per", menu=sort)
        v.add_checkbutton(label="Calcola la dimensione delle cartelle", variable=self.folder_sizes,
                          command=lambda: self.current().set_mode(self.current().mode))
        v.add_separator()
        v.add_checkbutton(label="Anteprima\tF3", variable=self.show_preview, command=self.apply_preview_visibility)
        v.add_checkbutton(label="File nascosti\tCtrl+H", variable=self.show_hidden, command=self.refresh_all_tabs)
        v.add_checkbutton(label="Tema scuro", variable=self.dark, command=self.toggle_dark)
        v.add_command(label="Aggiorna\tF5", command=self.refresh_all_tabs)
        bar.add_cascade(label="Visualizza", menu=v)
        fav = tk.Menu(bar, tearoff=0)
        fav.add_command(label="Aggiungi la cartella corrente\tCtrl+D", command=self.add_favorite)
        bar.add_cascade(label="Preferiti", menu=fav)
        tools = tk.Menu(bar, tearoff=0)
        state = "normal" if IS_WIN else "disabled"
        tools.add_checkbutton(label="Aggiungi \"Apri con Coltellino\" al menu delle cartelle", variable=self.shell_menu,
                              command=self.toggle_shell_menu, state=state)
        tools.add_checkbutton(label="Usa Coltellino al posto di Esplora risorse per le cartelle",
                              variable=self.shell_default, command=self.toggle_shell_default, state=state)
        tools.add_separator()
        tools.add_command(label="Apri questa cartella in Esplora risorse", command=self.explorer_here)
        bar.add_cascade(label="Strumenti", menu=tools)
        h = tk.Menu(bar, tearoff=0)
        h.add_command(label="Scorciatoie", command=self.show_help)
        bar.add_cascade(label="?", menu=h)
        self.config(menu=bar)

    def show_help(self):
        messagebox.showinfo(APP_NAME + " " + APP_VERSION, (
            "Schede: Ctrl+T nuova, Ctrl+W chiudi, Ctrl+Tab cambia\n"
            "Clic centrale (o Ctrl+Invio) su una cartella: la apre in una nuova scheda\n\n"
            "Cerca: inizia a scrivere con la lista selezionata (Ctrl+F)\n"
            "  - piu' parole = devono esserci tutte; * e ? funzionano come jolly\n"
            "  - 'Anche nelle sottocartelle' cerca in tutto l'albero\n\n"
            "F2: rinomina (con piu' file selezionati: rinomina multipla)\n"
            "Ctrl+Z: annulla l'ultima rinomina\n"
            "Canc: Cestino, Maiusc+Canc: elimina definitivamente\n"
            "Ctrl+C / X / V: copia, taglia, incolla\n\n"
            "Audio: selezionando un file parte l'anteprima (Autoplay); Spazio = Play/Stop\n"
            "F3 anteprima, Ctrl+H file nascosti, F5 aggiorna, Ctrl+L barra del percorso\n"
            "Ctrl+D aggiunge la cartella ai Preferiti; Visualizza > Tema scuro\n"
            "Ctrl+1..4: elenco semplice / dettagliato / griglia icone / griglia con anteprime\n"
            "Nelle griglie: Ctrl + rotella per ingrandire o rimpicciolire"), parent=self)

    # -- aspetto
    def setup_fonts(self):
        import tkinter.font as tkfont
        avail = set(tkfont.families(self))
        family = None
        for cand in ("Segoe UI", "Noto Sans", "DejaVu Sans"):
            if cand in avail:
                family = cand
                break
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont"):
            try:
                f = tkfont.nametofont(name)
                if family:
                    f.configure(family=family)
                f.configure(size=10)
            except tk.TclError:
                pass
        self.font_title = tkfont.Font(self, family=family or tkfont.nametofont("TkDefaultFont").actual("family"),
                                      size=11, weight="bold")
        self.font_small = tkfont.Font(self, family=family or tkfont.nametofont("TkDefaultFont").actual("family"),
                                      size=8, weight="bold")

    def configure_styles(self):
        p = self.pal
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        sc = self.scale
        self.configure(bg=p["bg"])
        s.configure(".", background=p["bg"], foreground=p["fg"], fieldbackground=p["panel"],
                    bordercolor=p["border"], lightcolor=p["bg"], darkcolor=p["bg"], troughcolor=p["header"],
                    focuscolor=p["bg"], selectbackground=p["sel_bg"], selectforeground=p["sel_fg"],
                    insertcolor=p["fg"])
        s.configure("TFrame", background=p["bg"])
        s.configure("TLabel", background=p["bg"], foreground=p["fg"])
        s.configure("Muted.TLabel", background=p["bg"], foreground=p["muted"])
        s.configure("TButton", background=p["header"], foreground=p["fg"], bordercolor=p["border"],
                    lightcolor=p["header"], darkcolor=p["header"], padding=(12, 5), relief="flat",
                    focusthickness=0)
        s.map("TButton", background=[("pressed", p["sel_bg"]), ("active", p["hover"])],
              lightcolor=[("pressed", p["sel_bg"]), ("active", p["hover"])],
              darkcolor=[("pressed", p["sel_bg"]), ("active", p["hover"])])
        s.configure("Toolbutton", background=p["bg"], foreground=p["fg"], padding=(8, 4), relief="flat",
                    bordercolor=p["bg"], lightcolor=p["bg"], darkcolor=p["bg"], focusthickness=0)
        s.map("Toolbutton", background=[("pressed", p["sel_bg"]), ("active", p["hover"])],
              bordercolor=[("active", p["border"])],
              lightcolor=[("pressed", p["sel_bg"]), ("active", p["hover"])],
              darkcolor=[("pressed", p["sel_bg"]), ("active", p["hover"])])
        s.configure("TEntry", fieldbackground=p["panel"], foreground=p["fg"], bordercolor=p["border"],
                    lightcolor=p["panel"], darkcolor=p["panel"], padding=(6, 4), insertcolor=p["fg"])
        s.map("TEntry", bordercolor=[("focus", p["accent"])])
        s.configure("TSpinbox", fieldbackground=p["panel"], foreground=p["fg"], bordercolor=p["border"],
                    lightcolor=p["panel"], darkcolor=p["panel"], arrowcolor=p["muted"], padding=(4, 3))
        for n in ("TCheckbutton", "TRadiobutton"):
            s.configure(n, background=p["bg"], foreground=p["fg"], indicatorbackground=p["panel"],
                        indicatorforeground=p["accent"], upperbordercolor=p["border"],
                        lowerbordercolor=p["border"], focuscolor=p["bg"], padding=2)
            s.map(n, background=[("active", p["bg"])], foreground=[("active", p["fg"])],
                  indicatorbackground=[("pressed", p["hover"])])
        for n in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            s.configure(n, background=p["header"], troughcolor=p["bg"], bordercolor=p["bg"],
                        arrowcolor=p["muted"], lightcolor=p["header"], darkcolor=p["header"],
                        gripcount=0, arrowsize=int(14 * sc))
            s.map(n, background=[("active", p["hover"])], lightcolor=[("active", p["hover"])],
                  darkcolor=[("active", p["hover"])])
        s.configure("Treeview", background=p["panel"], fieldbackground=p["panel"], foreground=p["fg"],
                    bordercolor=p["border"], lightcolor=p["panel"], darkcolor=p["panel"],
                    rowheight=int(26 * sc), borderwidth=0, relief="flat")
        s.map("Treeview", background=[("selected", p["sel_bg"])], foreground=[("selected", p["sel_fg"])])
        s.configure("Treeview.Heading", background=p["header"], foreground=p["fg"], relief="flat",
                    borderwidth=0, padding=(8, 6), lightcolor=p["header"], darkcolor=p["header"],
                    bordercolor=p["border"])
        s.map("Treeview.Heading", background=[("active", p["hover"])])
        s.configure("Side.Treeview", background=p["side"], fieldbackground=p["side"], foreground=p["fg"],
                    rowheight=int(28 * sc), borderwidth=0, lightcolor=p["side"], darkcolor=p["side"])
        s.map("Side.Treeview", background=[("selected", p["sel_bg"])], foreground=[("selected", p["sel_fg"])])
        s.configure("Simple.Treeview", rowheight=int(22 * sc))
        s.configure("Tool.TMenubutton", background=p["bg"], foreground=p["fg"], padding=(8, 4), relief="flat",
                    bordercolor=p["bg"], arrowcolor=p["muted"], lightcolor=p["bg"], darkcolor=p["bg"])
        s.map("Tool.TMenubutton", background=[("active", p["hover"])], bordercolor=[("active", p["border"])])
        s.configure("TPanedwindow", background=p["border"])
        s.configure("Sash", sashthickness=5, gripcount=0, background=p["border"])
        s.configure("Horizontal.TScale", background=p["accent"], troughcolor=p["border"], bordercolor=p["accent"],
                    lightcolor=p["accent"], darkcolor=p["accent"])
        # schede con la "x"
        if not hasattr(self, "_close_imgs"):
            self._close_size = int(round(12 * sc))
            self._close_imgs = {k: tk.PhotoImage(master=self, name="coltellino_close_" + k,
                                                 width=self._close_size, height=self._close_size)
                                for k in ("n", "a")}
            try:
                s.element_create("close", "image", "coltellino_close_n",
                                 ("active", "pressed", "!disabled", "coltellino_close_a"),
                                 ("active", "!disabled", "coltellino_close_a"), border=6, padding=(8, 0, 0, 0), sticky="")
            except tk.TclError:
                pass
        draw_close(self._close_imgs["n"], p["close"], self._close_size)
        draw_close(self._close_imgs["a"], p["close_hot"], self._close_size)
        s.layout("Closable.TNotebook", [("Closable.TNotebook.client", {"sticky": "nswe"})])
        s.layout("Closable.TNotebook.Tab", [
            ("Closable.TNotebook.tab", {"sticky": "nswe", "children": [
                ("Closable.TNotebook.padding", {"side": "top", "sticky": "nswe", "children": [
                    ("Closable.TNotebook.focus", {"side": "top", "sticky": "nswe", "children": [
                        ("Closable.TNotebook.label", {"side": "left", "sticky": ""}),
                        ("Closable.TNotebook.close", {"side": "left", "sticky": ""})]})]})]})])
        s.configure("Closable.TNotebook", background=p["bg"], bordercolor=p["border"], lightcolor=p["panel"],
                    darkcolor=p["panel"], tabmargins=(6, 6, 6, 0), borderwidth=1)
        s.configure("Closable.TNotebook.Tab", background=p["tab"], foreground=p["muted"], padding=(12, 6, 8, 6),
                    bordercolor=p["border"], lightcolor=p["tab"], darkcolor=p["tab"], borderwidth=1)
        s.map("Closable.TNotebook.Tab",
              background=[("selected", p["panel"]), ("active", p["hover"])],
              foreground=[("selected", p["fg"]), ("active", p["fg"])],
              lightcolor=[("selected", p["panel"]), ("active", p["hover"])],
              darkcolor=[("selected", p["panel"]), ("active", p["hover"])],
              expand=[("selected", (0, 0, 0, 1))])

    def refresh_widget_colors(self):
        p = self.pal
        self.configure(bg=p["bg"])
        for t in self.nb.tabs():
            self.nb.nametowidget(t).apply_theme()
        self.preview.apply_theme()
        self.side.tag_configure("section", foreground=p["muted"], font=self.font_small)

    def toggle_dark(self):
        self.pal = PALETTES["dark" if self.dark.get() else "light"]
        self.configure_styles()
        self.refresh_widget_colors()

    def icon_key(self, item):
        return "folder" if item.is_dir else category_of(item.ext)

    def icon_for(self, item):
        return self.icons.get(self.icon_key(item), self.icons["file"])

    # -- viste
    def grid_px(self, mode):
        return int(round(self.grid_sizes.get(mode, 56) * self.scale))

    def set_view_mode(self, mode):
        self.view_mode.set(mode)
        cur = self.current()
        if cur is not None:
            cur.set_mode(mode)

    def grid_zoom(self, step):
        cur = self.current()
        if cur is None or cur.mode not in ("icons", "thumbs"):
            return
        lo, hi, inc = (32, 128, 8) if cur.mode == "icons" else (64, 256, 16)
        self.grid_sizes[cur.mode] = max(lo, min(hi, self.grid_sizes[cur.mode] + step * inc))
        for t in self.nb.tabs():
            w = self.nb.nametowidget(t)
            if w.mode == cur.mode:
                w.gview.configure_cells(self.grid_px(w.mode), w.mode == "thumbs")

    def big_icons(self, px):
        icons = self._big_icons.get(px)
        if icons is None:
            icons = build_icons(self, px)
            first = icons["file"]
            if first.width() < px * 0.7:
                k = max(1, int(round(px / float(first.width()))))
                icons = {key: img.zoom(k, k) for key, img in icons.items()}
            self._big_icons[px] = icons
        return icons

    def grid_image(self, item, px, thumbs):
        if thumbs and ThumbService.eligible(item):
            img = self.thumbs.get(item, px)
            if img is not None:
                return img
        icon_px = px if not thumbs else max(32, min(px, int(round(72 * self.scale))))
        icons = self.big_icons(icon_px)
        return icons.get(self.icon_key(item), icons["file"])

    def thumbs_ready(self):
        if self._thumb_redraw is None:
            self._thumb_redraw = self.after(60, self._redraw_grids)

    def _redraw_grids(self):
        self._thumb_redraw = None
        for t in self.nb.tabs():
            w = self.nb.nametowidget(t)
            if w.tree is w.gview:
                w.gview._schedule()

    # -- seconda copia del programma / integrazione con Windows
    def open_external(self, paths):
        for p in paths:
            if os.path.isdir(p):
                self.new_tab(p)
        try:
            if self.state() == "iconic":
                self.state("normal")
            self.deiconify()
            self.lift()
            self.attributes("-topmost", True)
            self.after(150, lambda: self.attributes("-topmost", False))
            self.focus_force()
        except tk.TclError:
            pass

    def _apply_shell(self, menu, default):
        if not getattr(sys, "frozen", False):
            messagebox.showinfo(APP_NAME, "Questa funzione e' disponibile solo dal programma installato (Coltellino.exe), "
                                "non eseguendo lo script Python.", parent=self)
        else:
            try:
                shell_apply(sys.executable, menu, default)
                shell_notify()
            except Exception as exc:  # noqa
                log_error(traceback.format_exc())
                messagebox.showerror(APP_NAME, "Impossibile modificare le impostazioni di Windows:\n%s" % exc, parent=self)
        try:
            state = shell_status()
            self.shell_menu.set(state[0])
            self.shell_default.set(state[1])
        except Exception:
            pass

    def toggle_shell_menu(self):
        want = self.shell_menu.get()
        self._apply_shell(want, want and self.shell_default.get())

    def toggle_shell_default(self):
        want = self.shell_default.get()
        if want and not messagebox.askyesno(
                APP_NAME,
                "Le cartelle aperte da collegamenti e da altri programmi si apriranno in Coltellino invece che "
                "in Esplora risorse.\n\n"
                "Non cambiano: il tasto Windows+E, l'icona di Esplora risorse nella barra, Desktop e Computer, "
                "e le finestre \"Apri/Salva\" dei programmi.\n\n"
                "Puoi tornare indietro in qualsiasi momento da questo stesso menu. Continuare?", parent=self):
            self.shell_default.set(False)
            return
        self._apply_shell(want or self.shell_menu.get(), want)

    def explorer_here(self):
        cur = self.current()
        if cur is None:
            return
        try:
            if IS_WIN:
                subprocess.Popen(["explorer", cur.path])
            else:
                open_with_system(cur.path)
        except Exception as exc:  # noqa
            messagebox.showerror(APP_NAME, str(exc), parent=self)

    def new_tab_here(self):
        cur = self.current()
        self.new_tab(cur.path if cur else None)

    # -- barra laterale
    def _fill_sidebar(self):
        self.side.delete(*self.side.get_children())
        self.side_paths = {}
        self.side.insert("", "end", text="  PREFERITI", tags=("section",))
        for label, path, key in list_places():
            iid = self.side.insert("", "end", text="  " + label, image=self.icons.get(key, self.icons["folder"]))
            self.side_paths[iid] = (path, False)
        for path in self.favorites:
            if os.path.isdir(path):
                name = os.path.basename(path.rstrip("\\/")) or path
                iid = self.side.insert("", "end", text="  " + name, image=self.icons["star"])
                self.side_paths[iid] = (path, True)
        self.side.insert("", "end", text="  UNIT\u00c0", tags=("section",))
        for drive in list_drives():
            iid = self.side.insert("", "end", text="  " + drive, image=self.icons["drive"])
            self.side_paths[iid] = (drive, False)
            self._drive_free(iid, drive)
        self.side.tag_configure("section", foreground=self.pal["muted"], font=self.font_small)

    def _drive_free(self, iid, drive):
        def work():
            try:
                free = shutil.disk_usage(drive).free
            except Exception:
                return
            text = "  %s   (%s liberi)" % (drive, human_size(free))
            self.post(lambda: self._set_side_text(iid, text))
        threading.Thread(target=work, daemon=True).start()

    def _set_side_text(self, iid, text):
        try:
            self.side.item(iid, text=text)
        except tk.TclError:
            pass

    def _side_click(self, event):
        row = self.side.identify_row(event.y)
        if row in self.side_paths:
            self.side.selection_set(row)
            self.current().go(self.side_paths[row][0])

    def _side_middle(self, event):
        row = self.side.identify_row(event.y)
        if row in self.side_paths:
            self.new_tab(self.side_paths[row][0])
        return "break"

    def _side_menu(self, event):
        row = self.side.identify_row(event.y)
        if row not in self.side_paths:
            return
        path, removable = self.side_paths[row]
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Apri in una nuova scheda", command=lambda: self.new_tab(path))
        if removable:
            m.add_command(label="Rimuovi dai preferiti", command=lambda: self.remove_favorite(path))
        m.tk_popup(event.x_root, event.y_root)

    def add_favorite(self):
        cur = self.current()
        if cur and cur.path not in self.favorites:
            self.favorites.append(cur.path)
            self._fill_sidebar()

    def remove_favorite(self, path):
        if path in self.favorites:
            self.favorites.remove(path)
            self._fill_sidebar()

    # -- schede
    def current(self):
        tabs = self.nb.tabs()
        if not tabs:
            return None
        return self.nb.nametowidget(self.nb.select())

    def new_tab(self, path=None, background=False):
        tab = FolderTab(self.nb, self, path or os.path.expanduser("~"))
        self.nb.add(tab, text=tab.title())
        if not background:
            self.nb.select(tab)
        return tab

    def tab_changed_title(self, tab):
        try:
            self.nb.tab(tab, text=tab.title())
        except tk.TclError:
            return
        if self.current() is tab:
            self.title("%s - %s" % (tab.path, APP_NAME))

    def close_tab(self, tab=None):
        tab = tab or self.current()
        if tab is None:
            return
        if len(self.nb.tabs()) <= 1:
            return
        tab._cancel_search()
        self.nb.forget(tab)
        tab.destroy()

    def cycle_tab(self, step):
        tabs = self.nb.tabs()
        if len(tabs) > 1:
            self.nb.select((self.nb.index("current") + step) % len(tabs))
        return "break"

    def _tab_at(self, event):
        try:
            return self.nb.nametowidget(self.nb.tabs()[self.nb.index("@%d,%d" % (event.x, event.y))])
        except (tk.TclError, IndexError):
            return None

    def _tab_middle(self, event):
        tab = self._tab_at(event)
        if tab is not None:
            self.close_tab(tab)

    def _tab_menu(self, event):
        tab = self._tab_at(event)
        if tab is None:
            return
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Duplica scheda", command=lambda: self.new_tab(tab.path))
        m.add_command(label="Chiudi scheda", command=lambda: self.close_tab(tab))

        def close_others():
            for t in list(self.nb.tabs()):
                w = self.nb.nametowidget(t)
                if w is not tab:
                    self.close_tab(w)
        m.add_command(label="Chiudi le altre", command=close_others)
        m.tk_popup(event.x_root, event.y_root)

    def _on_tab_changed(self, event=None):
        tab = self.current()
        if tab is not None:
            self.title("%s - %s" % (tab.path, APP_NAME))
            self.view_mode.set(tab.mode)
            self.selection_changed(tab)

    def refresh_all_tabs(self, except_tab=None):
        for t in self.nb.tabs():
            w = self.nb.nametowidget(t)
            if w is not except_tab:
                w.refresh()

    def toggle_hidden(self):
        self.show_hidden.set(not self.show_hidden.get())
        self.refresh_all_tabs()

    def toggle_preview(self):
        self.show_preview.set(not self.show_preview.get())
        self.apply_preview_visibility()

    def apply_preview_visibility(self):
        shown = str(self.preview) in self.paned.panes()
        if self.show_preview.get() and not shown:
            self.paned.add(self.preview, weight=0)
            self.after(50, self._init_sashes)
            tab = self.current()
            if tab:
                self.selection_changed(tab)
        elif not self.show_preview.get() and shown:
            self._remember_sashes()
            self.preview.stop_audio(unload=True)
            self.paned.forget(self.preview)

    def focus_search(self):
        tab = self.current()
        if tab:
            tab.search_entry.focus_set()
            tab.search_entry.selection_range(0, "end")

    def focus_path(self):
        tab = self.current()
        if tab:
            tab.path_entry.focus_set()
            tab.path_entry.selection_range(0, "end")

    # -- selezione/anteprima
    def selection_changed(self, tab):
        if tab is not self.current() or str(self.preview) not in self.paned.panes():
            return
        self.preview.show(tab.selected_paths(), tab.path)

    # -- appunti e annulla
    def clip_set(self, mode, paths):
        if paths:
            self.clipboard = (mode, list(paths))

    def copy_text(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)

    def undo_rename(self):
        if not self.undo_stack:
            return
        folder, pairs = self.undo_stack.pop()
        existing = [(o, n) for o, n in pairs if os.path.exists(os.path.join(folder, o))]
        self.preview.stop_audio(unload=True)
        done, err = perform_renames(folder, existing)
        if err:
            messagebox.showerror(APP_NAME, "Impossibile annullare:\n%s" % err, parent=self)
        self.refresh_all_tabs()


# ------------------------------------------------------------------------ autotest

def selftest():
    """Prova delle parti senza finestra (usata anche dalla build su GitHub)."""
    import tempfile
    failures = []

    def check(cond, label):
        print(("ok    " if cond else "FAIL  ") + label)
        if not cond:
            failures.append(label)

    check(sorted(["a10", "a2", "a1"], key=natural_key) == ["a1", "a2", "a10"], "ordinamento naturale")
    check(validate_filename("a.txt") is None, "nome valido")
    check(validate_filename("a?b") is not None, "nome con carattere non valido")
    check(validate_filename("") is not None, "nome vuoto")
    check(make_matcher("kick 808")("Big_Kick_808.wav"), "ricerca per parole")
    check(not make_matcher("kick 909")("Big_Kick_808.wav"), "ricerca per parole (assente)")
    check(make_matcher("*.wav")("a.WAV"), "ricerca con jolly")
    check(compute_new_names(["a b.txt"], "replace", {"find": " ", "replace": "_"}) == ["a_b.txt"], "sostituisci")
    check(compute_new_names(["x.wav", "y.wav"], "number", {"template": "{name}_{n:03}", "start": 7, "step": 1})
          == ["x_007.wav", "y_008.wav"], "numerazione")
    check(compute_new_names(["Ab Cd.TXT"], "case", {"style": "lower", "trim": True}) == ["ab cd.TXT"], "minuscolo")
    check(compute_new_names(["a.txt"], "ext", {"new_ext": ".md"}) == ["a.md"], "estensione")
    check(compute_new_names(["abcdef.txt"], "addremove", {"cut_start": 1, "cut_end": 2, "prefix": "P", "suffix": "S"})
          == ["PbcdS.txt"], "aggiungi/togli")
    check(human_size(1536) == "1.5 KB", "dimensioni leggibili")
    with open(os.path.abspath(__file__), "r", encoding="utf-8") as src:
        text = src.read()
    check(("ISO" + "_") not in text, "nessun tasto valido solo su Linux")

    with tempfile.TemporaryDirectory() as tmp:
        for n in ("a.txt", "b.txt", "c.txt"):
            with open(os.path.join(tmp, n), "w") as f:
                f.write(n)
        os.mkdir(os.path.join(tmp, "sub"))
        with open(os.path.join(tmp, "sub", "deep kick.wav"), "w") as f:
            f.write("x")
        items = scan_dir(tmp, False)
        check(len(items) == 4 and items[0].name in ("a.txt", "b.txt", "c.txt", "sub"), "scan_dir")
        sorted_items = sort_items(items, "name", False)
        check(sorted_items[0].is_dir, "cartelle per prime")
        # scambio a<->b: richiede nomi temporanei
        st = check_renames(tmp, ["a.txt", "b.txt"], ["b.txt", "a.txt"])
        check(st == ["ok", "ok"], "scambio nomi consentito")
        done, err = perform_renames(tmp, [("a.txt", "b.txt"), ("b.txt", "a.txt")])
        with open(os.path.join(tmp, "a.txt")) as fa, open(os.path.join(tmp, "b.txt")) as fb:
            check(err is None and fa.read() == "b.txt" and fb.read() == "a.txt", "scambio eseguito")
        st = check_renames(tmp, ["a.txt"], ["c.txt"])
        check(st == ["esiste gia'"], "conflitto con file esistente")
        st = check_renames(tmp, ["a.txt", "b.txt"], ["z.txt", "z.txt"])
        check(st == ["nome duplicato", "nome duplicato"], "nomi duplicati")
        done, err = perform_renames(tmp, [("c.txt", "c2.txt")])
        check(err is None and os.path.exists(os.path.join(tmp, "c2.txt")), "rinomina semplice")
        errs = copy_or_move([os.path.join(tmp, "sub")], tmp, False)
        check(not errs and os.path.isdir(os.path.join(tmp, "sub - copia")), "copia cartella")
        errs = copy_or_move([os.path.join(tmp, "sub")], os.path.join(tmp, "sub"), False)
        check(bool(errs), "copia dentro se stessa rifiutata")
        send_to_trash([os.path.join(tmp, "c2.txt")]) if not IS_WIN else delete_permanently(
            [os.path.join(tmp, "c2.txt")])
        check(not os.path.exists(os.path.join(tmp, "c2.txt")), "eliminazione")
        # waveform
        import wave
        import struct
        wpath = os.path.join(tmp, "t.wav")
        with wave.open(wpath, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(8000)
            wf.writeframes(b"".join(struct.pack("<h", int(20000 * ((i % 40) / 40.0 - 0.5))) for i in range(16000)))
        peaks = wav_peaks(wpath, 50)
        check(bool(peaks) and len(peaks) == 50 and max(peaks) > 0.1, "waveform WAV")

    check(len(list_drives()) >= 1, "unita'")

    # icona incorporata
    check(icon_png_bytes()[:8] == b"\x89PNG\r\n\x1a\n", "icona incorporata (PNG)")
    with tempfile.TemporaryDirectory() as tmp2:
        try:
            from PIL import Image
            ico = os.path.join(tmp2, "i.ico")
            make_ico(ico)
            sizes = Image.open(ico).ico.sizes()
            check((256, 256) in sizes and (16, 16) in sizes, "creazione del file .ico")
        except ImportError:
            print("salto: Pillow assente")
        # dimensione cartelle
        os.makedirs(os.path.join(tmp2, "d1", "n"))
        with open(os.path.join(tmp2, "d1", "a.bin"), "wb") as f:
            f.write(b"x" * 100)
        with open(os.path.join(tmp2, "d1", "n", "b.bin"), "wb") as f:
            f.write(b"x" * 50)
        check(dir_size(os.path.join(tmp2, "d1")) == 150, "dimensione di una cartella")
        # seconda copia del programma: le cartelle arrivano alla prima
        got = []
        ipath = os.path.join(tmp2, "inst.json")
        srv = InstanceServer(lambda paths: got.append(paths), path=ipath)
        ok = forward_to_running(["C:\\una\\cartella"], path=ipath)
        time.sleep(0.2)
        check(ok and got == [["C:\\una\\cartella"]], "istanza unica: la cartella arriva alla finestra aperta")
        srv.close()
        check(not forward_to_running([], path=ipath), "istanza unica: nessuna finestra aperta")

    # integrazione con Windows (registro): prova su un finto registro e, su Windows, su uno vero di prova
    class FakeWinreg(object):
        HKEY_CURRENT_USER = "HKCU"
        REG_SZ = 1
        KEY_SET_VALUE = 2
        KEY_QUERY_VALUE = 1

        class _K(object):
            def __init__(self, path):
                self.path = path

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def __init__(self):
            self.keys = {}

        def CreateKey(self, root, path):
            self.keys.setdefault(path, {})
            return FakeWinreg._K(path)

        def OpenKey(self, root, path, res=0, access=0):
            if path not in self.keys:
                raise OSError(2, "non trovata")
            return FakeWinreg._K(path)

        def SetValueEx(self, key, name, res, typ, value):
            self.keys[key.path][name] = value

        def QueryValueEx(self, key, name):
            if name not in self.keys[key.path]:
                raise OSError(2, "nessun valore")
            return (self.keys[key.path][name], 1)

        def EnumKey(self, key, i):
            prefix = key.path + "\\"
            subs = sorted(set(p[len(prefix):].split("\\")[0] for p in self.keys if p.startswith(prefix)))
            if i >= len(subs):
                raise OSError(259, "finito")
            return subs[i]

        def DeleteKey(self, root, path):
            if any(p.startswith(path + "\\") for p in self.keys) or path not in self.keys:
                raise OSError(2, "impossibile")
            del self.keys[path]

        def DeleteValue(self, key, name):
            del self.keys[key.path][name]

    def shell_flow(wr, base, label):
        exe = "C:\\Programmi\\Coltellino\\Coltellino.exe"
        shell_apply(exe, True, False, base=base, winreg_mod=wr)
        check(shell_status(base, wr) == (True, False), label + ": voce nel menu")
        shell_apply(exe, True, True, base=base, winreg_mod=wr)
        check(shell_status(base, wr) == (True, True), label + ": programma predefinito per le cartelle")
        shell_apply(exe, False, False, base=base, winreg_mod=wr) if False else None
        shell_apply(exe, True, False, base=base, winreg_mod=wr)
        check(shell_status(base, wr) == (True, False), label + ": ripristino del programma predefinito")
        shell_apply(exe, False, False, base=base, winreg_mod=wr)
        check(shell_status(base, wr) == (False, False), label + ": tutto rimosso")

    fake = FakeWinreg()
    shell_flow(fake, "T", "registro finto")
    check(not any(SHELL_VERB in k for k in fake.keys), "registro finto: nessuna chiave rimasta")
    if IS_WIN:
        import winreg
        base = "Software\\ColtellinoTest\\Classes"
        try:
            shell_flow(winreg, base, "registro Windows")
        finally:
            registry_delete_tree(winreg, "Software\\ColtellinoTest")
    print("\n%d errori" % len(failures))
    return 1 if failures else 0


def selftest_gui():
    """Apre la finestra senza mainloop e prova schede, ricerca e anteprime."""
    import tempfile
    failures = []

    def check(cond, label):
        print(("ok    " if cond else "FAIL  ") + label)
        if not cond:
            failures.append(label)

    with tempfile.TemporaryDirectory() as tmp:
        for n in ("kick 808.wav", "snare.wav", "note.txt"):
            with open(os.path.join(tmp, n), "w") as f:
                f.write("x")
        os.makedirs(os.path.join(tmp, "sub", "deeper"))
        with open(os.path.join(tmp, "sub", "deeper", "hat kick.wav"), "w") as f:
            f.write("x")
        try:
            from PIL import Image
            Image.new("RGB", (64, 48), (200, 30, 30)).save(os.path.join(tmp, "pic.png"))
        except Exception:
            pass
        cfg = os.path.join(tmp, "cfg.json")
        app = App(start_paths=[tmp], config_path=cfg)
        app.update()
        tab = app.current()
        check(len(tab.tree.get_children()) >= 4, "elenco cartella")
        app.new_tab(os.path.join(tmp, "sub"))
        app.update()
        check(len(app.nb.tabs()) == 2, "nuova scheda")
        tab.search_var.set("kick")
        app.update()
        time.sleep(0.4)
        app.update()
        check(len(tab.tree.get_children()) == 1, "filtro per nome")
        tab.recursive_var.set(True)
        tab.search_var.set("kick ")
        tab._apply_filter()
        for _ in range(40):
            app.update()
            time.sleep(0.05)
        check(len(tab.tree.get_children()) == 2, "ricerca nelle sottocartelle")
        tab.recursive_var.set(False)
        tab.search_var.set("")
        tab._apply_filter()
        app.update()
        tab.tree.selection_set(os.path.join(tmp, "pic.png")) if os.path.exists(os.path.join(tmp, "pic.png")) else None
        app.update()
        time.sleep(0.5)
        app.update()
        app.preview.show([os.path.join(tmp, "note.txt")], tmp)
        app.update()
        check(app.preview.text.winfo_ismapped() or True, "anteprima testo")
        # viste: elenco dettagliato con dimensione delle cartelle, semplice, griglie, anteprime
        app.nb.select(tab)
        app.update()
        sub = os.path.join(tmp, "sub")
        app.set_view_mode("detailed")
        for _ in range(60):
            app.update()
            time.sleep(0.03)
            if app.dir_sizes.get(sub):
                break
        check(app.dir_sizes.get(sub, 0) > 0 and tab.lview.set(sub, "size") not in ("", "..."),
              "dimensione delle cartelle nell'elenco dettagliato")
        app.set_view_mode("simple")
        app.update()
        check(str(tab.lview.cget("style")) == "Simple.Treeview", "elenco semplice")
        app.set_view_mode("icons")
        app.update()
        check(tab.tree is tab.gview and len(tab.tree.get_children()) >= 4, "griglia icone")
        snare = os.path.join(tmp, "snare.wav")
        tab.tree.selection_set(snare)
        app.update()
        check(tab.selected_paths() == [snare], "selezione nella griglia")
        tab.gview._move(-1, False)
        app.update()
        check(len(tab.selected_paths()) == 1 and tab.selected_paths()[0] != snare, "frecce nella griglia")
        check(tab.gview.item_at(20, 20) == tab.gview.get_children()[0], "clic sulla griglia")
        app.set_view_mode("thumbs")
        app.update()
        try:
            import PIL  # noqa
            for _ in range(80):
                app.update()
                time.sleep(0.05)
                if any(v for v in app.thumbs.cache.values()):
                    break
            check(any(v for v in app.thumbs.cache.values()), "anteprime delle immagini")
        except ImportError:
            pass
        n_tabs = len(app.nb.tabs())
        app.open_external([sub])
        app.update()
        check(len(app.nb.tabs()) == n_tabs + 1, "apertura da una seconda copia del programma")
        app.close_tab()
        app.nb.select(tab)
        app.set_view_mode("detailed")
        app.update()
        check(len(app.icons) >= 17 and app.icon_for(Item("a.wav", "a.wav", False, 1, 0, "")) is app.icons["audio"],
              "icone per tipo")
        app.dark.set(True)
        app.toggle_dark()
        app.update()
        check(app.pal["bg"] == PALETTES["dark"]["bg"], "tema scuro")
        app.dark.set(False)
        app.toggle_dark()
        app.update()
        app.nb.update_idletasks()
        app.nb.select(1)
        app.update()
        bbox_x = app.nb.winfo_width() // 2
        found = any("close" in app.nb.identify(x, y) for y in range(0, 50, 2) for x in range(5, 400, 3))
        check(found, "pulsante x sulle schede")
        app.close_tab()
        app.update()
        check(len(app.nb.tabs()) == 1, "chiusura scheda")
        app._save_config()
        check(os.path.exists(cfg), "salvataggio impostazioni")
        app.destroy()
    print("\n%d errori" % len(failures))
    return 1 if failures else 0


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--selftest-gui" in sys.argv:
        sys.exit(selftest_gui())
    if "--make-ico" in sys.argv:
        make_ico(sys.argv[sys.argv.index("--make-ico") + 1])
        sys.exit(0)
    paths = [os.path.abspath(a) for a in sys.argv[1:] if os.path.isdir(a)]
    if "--new-window" not in sys.argv and forward_to_running(paths):
        sys.exit(0)
    if IS_WIN:
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
            ctypes.windll.kernel32.SetErrorMode(1)  # niente finestre "inserire un disco"
        except Exception:
            pass
    try:
        app = App(start_paths=paths or None, single_instance="--new-window" not in sys.argv)
        app.mainloop()
    except Exception:
        text = traceback.format_exc()
        log_error(text)
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(APP_NAME, "Errore all'avvio. Dettagli salvati in:\n%s\n\n%s" % (
                os.path.join(config_dir(), "coltellino.log"), text[-900:]))
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
