@"
# Mission 5 : résultats (données d'entraînement G00)

## Taux de prix bien lus par prétraitement (5 captures)
| Prétraitement | Bien lus | Total | Taux |
|---|---|---|---|
| brut | 4 | 5 | 80 % |
| agrandi | 4 | 5 | 80 % |
| binarise | 4 | 5 | 80 % |
| recadre | 5 | 5 | 100 % |
| recadre+agrandi+binarise | 5 | 5 | 100 % |

Prétraitement retenu : recadre+agrandi+binarise.

## Détection des annonces suspectes (cas simulés)
| | Signalée suspecte | Signalée conforme |
|---|---|---|
| Vraiment suspecte | 3 | 0 |
| Vraiment conforme | 0 | 3 |

Précision = 1.00, Rappel = 1.00
"@ | Set-Content -Encoding utf8 mission5\resultats_mission5.md
git add mission5
git commit -m "Mission 5: résultats"
git push