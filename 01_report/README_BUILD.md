# Сборка отчёта по практической работе № 1.6 (`SPbPU-BCI-template`)

Отчёт оформлен в официальном шаблоне `SPbPU-BCI-template` по принципу **IMRAD**, с алгоритмами в окружении `algorithm` (`algorithm2e`) и автоматической библиографией (`biber` + `biblatex-gost`).

## Что нужно заполнить перед финальной сборкой

1. Откройте `my_folder/ch_content.tex` и замените заглушки `[FirstName LastName]`, `[Имя Отчество Фамилия]` и `email@spbstu.ru` на свои данные.
2. Если у вас есть отдельный `.tex`-файл титульного листа из документов курса, подключите его через `\input{...}` в `my_chapter.tex` сразу после `\begin{document}` (или объедините с готовым PDF).

## Команды сборки (TeXLive + `biber`)

В командной строке в корне распакованной папки выполните:

```bash
pdflatex my_chapter.tex
biber my_chapter
pdflatex my_chapter.tex
pdflatex my_chapter.tex
```

Готовый документ появится в файле `my_chapter.pdf`.

*(Также проект можно загрузить этим архивом напрямую в Overleaf — в настройках Menu -> Compiler выбрать `pdfLaTeX`, после чего Overleaf автоматически вызовет `biber` и соберёт PDF.)*
