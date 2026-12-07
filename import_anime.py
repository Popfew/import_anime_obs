from pathlib import Path
from enum import Enum
import re
import requests
import time
import random

class ColumnsName(Enum):
    RUS_NAME = 0
    ORIG_NAME = 1
    ALT_NAMES = 2
    ADDED_FAV = 3
    VIEWING_STATUS = 4
    MY_RATING = 5

API_URL = "https://shikimori.io/api/graphql"
HEADERS = {
    "User-Agent": "Popfew",
    "Content-Type": "application/json"
}
def getJSONQuery(title: str):
    return f"""
    {{
        animes(search: "{title}", limit: 1, kind: "!tv_special") {{
            name
            russian
            licenseNameRu
            english
            japanese
            synonyms
            kind
            rating
            score
            status
            episodes
            releasedOn {{
                date
            }}
            season

            poster {{
                originalUrl
            }}

            genres {{
                russian
            }}
            studios {{
                name
            }}

            description
        }}
    }}
    """


def createMDText(content, poster_path: Path) -> str:
    meta_data = f"""
    ---
    tags:
    \t- Anime
    aliases:
    \t- {content["name"]}
    \t- {content["japanese"]}
    \t- {content["licenseNameRu"]}
    """
    meta_data += "\n".join(f"\t- {x}" for x in content["synonyms"])
    meta_data += f"""
    english: {content["english"]}
    kind: {content["kind"]}
    rating: {content["rating"]}
    score: {content["score"]}
    status: {content["status"]}
    episodes: {content["episodes"]}
    releasedOn: {content["releasedOn"]["date"]}
    season: {content["season"]}
    cover:
    \t- - {poster_path}
    genres:
    """
    meta_data += "\n".join(f"\t- {x}" for x in content["genres"]["russian"])
    meta_data += "studios:"
    meta_data += "\n".join(f"\t- {x}" for x in content["studios"]["name"])
    meta_data += "---"
    meta_data += f"""

    # Синопсис
    {content["description"]}

    # Связанное:
    """
    for related in content["related"]:
            meta_data += f"\t- [[{related["anime"]["name"] if not related["anime"] is None else related["manga"]["name"]}|{content["russian"]}]] *{related["anime"]["relationText"]}*"
    meta_data += "\n---"

    return meta_data

def checkSuccessJSONResponse(response: requests.Response):
    print(response.text[:18])
    print("{\"data\":{\"animes\":")
    try:
        response.raise_for_status()
    except requests.HTTPError as e:
        raise e
    if not "application/json" in response.headers["Content-Type"]:
        raise requests.exceptions.InvalidJSONError("Response wasn't JSON object")
    if not "{\"data\":{\"animes\":" in response.text[:17]:
        raise requests.exceptions.InvalidJSONError(f"JSON object empty or error: {response.text}")


def downloadPoster(url_poster: str, file_name: str) -> Path:
    DIR_ANIME_POSTERS=r'C:\Users\Moti\Documents\ObsidianValues\Working_Value\Bases\Anime Posters'

    try:
        img_response = requests.get(url_poster,stream=True)
    except requests.exceptions.Timeout:
        raise SystemExit("Failed to download the cover")
    except requests.exceptions.ConnectionError as e:
        raise e
    
    try:
        img_response.raise_for_status() # Нужно обработать исключение
    except requests.HTTPError as e:
        raise e
        
    anime_poster = Path(DIR_ANIME_POSTERS) / (file_name + ".jpeg")
    with open(anime_poster, "wb") as file:
        if not file.writable():
            raise SystemExit("Failed to write cover to the disk")
        for chunk in img_response.iter_content(8192):
            file.write(chunk)

    return anime_poster

def getResponse(title, url: str, headers: dict, timeout=10):
    while(True):
        try:
            response = requests.post(
                API_URL,
                headers=HEADERS,
                json={"query": getJSONQuery(title)},
                timeout=10
            )
        except requests.exceptions.Timeout:
            user_response = ''
            while(user_response != 'Y' and user_response != 'N'):
                user_response = input("Connection timed out, wanna try again? [Y/N]: ")

            if user_response == 'N':
                raise SystemExit("Connection timeout")
            if user_response == 'Y':
                continue
                
        except requests.exceptions.ConnectionError as e:
            raise e
        else:
            return response

def findAnime(title_list: list[str]):
    try:
        for title, json_key in zip(title_list, ("russian", "name", "synonyms")):
            if title == "Не указаны":
                continue
            
            for t in title.split(','): # Создан для ебанного третьего столбца, в строке которой альт. названия разделены ','
                response = getResponse(t, API_URL, HEADERS)
                checkSuccessJSONResponse(response)
                anime = response.json()
                if json_key == "synonyms":
                    for j_k in json_key:
                        if t == anime[j_k]:
                            return anime
                else:
                    if t == anime[json_key]:
                        return anime
        else:
            return None
    except requests.exceptions.ConnectionError as e:
        raise e
    except requests.HTTPError as e:
        raise e
    except requests.exceptions.InvalidJSONError as e:
        raise e
    except requests.exceptions.JSONDecodeError as e:
        raise e
    

def createMDFile(content: requests.Response, viewing_status: str, poster: Path):
    DIR_ANIME_NOTES = Path(r'C:\Users\Moti\Documents\ObsidianValues\Working_Value\Аниме')
    TITLE_NAME = str(content[ColumnsName.RUS_NAME])
    path = Path(DIR_ANIME_NOTES)
    match viewing_status:
        case "В планах":
            path /= 'В планах' / TITLE_NAME
        case "Просмотрено":
            path /= 'Просмотрено' / TITLE_NAME
        case "Смотрю":
            path /= 'Смотрю' / TITLE_NAME
        case "Брошено":
            path /= 'Брошено' / TITLE_NAME
    path.parent.mkdir(exist_ok=True)
    path.write_text(createMDText(content, poster))

if __name__ == "__main__":
    with open(r'C:\Users\Moti\Downloads\Anixart_Bookmarks_19.csv', "r", encoding="utf-8") as file:
        if not file.readable():
            raise SystemExit("Failed open file!")
        file.readline() # Пропуск заглавной строки
        for line in file:
            splited_line = line.split(';')
            splited_line.pop(0) # Удаляет столбец с порядковым номером строки, в ней нет необходимости

            if "[Удалено]" in splited_line:
                continue

            try:
                anime = findAnime(splited_line[:3])
                if not ColumnsName.ORIG_NAME.value in anime[""]
                poster_file_name = downloadPoster(anime["poster"]["originalUrl"], anime["english"])
            except requests.exceptions.ConnectionError as e:
                raise SystemExit("Connection error: ", e)
            except requests.exceptions.HTTPError as e:
                raise SystemExit("HTTP error: ", e)
            except requests.exceptions.InvalidJSONError as e:
                raise SystemExit("Invalid JSON error: ", e)
            except requests.exceptions.JSONDecodeError as e:
                raise SystemExit("Failed to decode the JSON response: ", e)

            createMDFile(anime, splited_line[ColumnsName.VIEWING_STATUS.value], poster_file_name)
            time.sleep(random.uniform(0.5, 2))


# with open(r'C:\Users\Moti\Downloads\Anixart_Bookmarks_19.csv', "r", encoding="utf-8") as file:
#     if not file.readable():
#         print("File doesn't open")
#     for line in file:
