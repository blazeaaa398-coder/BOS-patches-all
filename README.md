# БОС — все патчи одним источником

Один чистый источник Morphe: только согласованные приложения
(YouTube/Music, Facebook, X/Instagram, LinkedIn, Maps/Gmail/Photos,
Proton, Brave, Outlook, VK, Spotify, Gboard, Busuu и др.) плюс
аудированные Komoot, Amazon, Lyfta, Booking.com, Symfonium.
Хлам, Reddit и Telegram вырезаны на уровне сборки (allowlist в
`merge.py`).

Добавить в Morphe:
https://morphe.software/add-source?github=blazeaaa398-coder/BOS-patches-all&name=БОС%20Все%20патчи

`merge.py` скачивает последние релизы BOS-форков и сливает их .mpp
в один multidex-бандл, оставляя только allowlist-приложения.
GPL-3.0, как и исходные проекты.
