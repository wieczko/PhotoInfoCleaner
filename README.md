# PhotoInfoCleaner

Prosta aplikacja desktopowa z graficznym interfejsem do usuwania metadanych z obrazów i filmów. Oryginały są zachowywane, a kopie bez metadanych trafiają do wybranego folderu z końcówką `_clean` w nazwie.

## Wymagania

- Python 3 z modułem Tkinter
- [ExifTool](https://exiftool.org/)

Na macOS zainstaluj ExifTool przez Homebrew:

```sh
brew install exiftool
```

## Uruchomienie

```sh
python3 main.py
```

Dodaj pliki, wybierz folder wynikowy i kliknij **Oczyść pliki**. Aplikacja używa ExifTool z opcją `-all=` i nie rekompresuje mediów. Obsługa konkretnych formatów i rodzajów metadanych zależy od ExifTool.
