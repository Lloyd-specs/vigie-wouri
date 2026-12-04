from PIL import Image
from vigie.photos import analyser_photo, supprimer_metadonnees


def test_analyse_photo():
    resultat = analyser_photo("tests/image_test.jpg")
    assert resultat["format"] == "JPEG"
    assert resultat["largeur"] == 300
    assert resultat["hauteur"] == 200
    assert len(resultat["sha256"]) == 64


def test_suppression_exif():
    destination = "tests/image_nettoyee.jpg"
    supprimer_metadonnees("tests/image_test.jpg", destination)

    with Image.open(destination) as image:
        assert len(image.getexif()) == 0
