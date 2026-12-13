import os

import pytest

import image_fetch
import link_relay as lr

PIL = pytest.importorskip("PIL")


def test_threads_images_one_per_item():
    t = ('"image_versions2":{"candidates":[{"height":1350,"url":"https:\\/\\/cdn.x\\/a\\/A.jpg?x=1","width":1080},'
         '{"url":"https:\\/\\/cdn.x\\/a\\/A.jpg?x=2"}]} "image_versions2":{"candidates":[{"url":"https:\\/\\/cdn.x\\/b\\/B.jpg"}]}')
    assert [image_fetch._key(u) for u in image_fetch.threads_images(t)] == ["A.jpg", "B.jpg"]


def test_video_urls_never_treated_as_image():
    for u in ["https://www.facebook.com/reel/123", "https://www.youtube.com/watch?v=x", "https://www.facebook.com/share/r/abc/",
              "https://www.tiktok.com/@a/video/1"]:
        with pytest.raises(image_fetch.NotImage):
            image_fetch.find_images(u)


class Api:
    base, h = "http://x", {}

    def __init__(self):
        self.uploads, self.sched = [], []
        self._brand_pages = {"1": {"name": "Kaki Viral Media", "picture": ""}}

    def upload(self, path, content_type="video/mp4"):
        self.uploads.append((path, content_type))
        return f"https://media.tikt0k.me/external/{len(self.uploads)}.jpg"

    def schedule(self, url, sid, posts, profile, stagger, slots, **kw):
        self.sched.append((url, posts, kw))
        return {"created": [{"pageId": p["pageId"], "scheduled_at": "2026-12-14T10:00:00Z"} for p in posts], "skipped": []}


def test_image_post_flow(tmp_path, monkeypatch):
    from PIL import Image

    def fake_fetch_image(url, td, cookiefile="", proxy="", index=0):
        p = os.path.join(td, "image.jpg")
        Image.new("RGB", (1080, 1350), (90, 140, 60)).save(p)
        return {"path": p, "title": "Isu semasa", "description": "", "thumb": "", "kind": "image", "width": 1080, "height": 1350}

    def no_video(*a, **k):
        raise lr.DownloadError("tiada video")
    monkeypatch.setattr(image_fetch, "fetch_image", fake_fetch_image)
    import branding
    pic = str(tmp_path / "dp.png")
    Image.new("RGB", (200, 200), (250, 200, 30)).save(pic)
    monkeypatch.setattr(branding, "_download_picture", lambda pid, url: pic)
    asked = []

    def ask_factory(settings, path):
        assert path.endswith(".jpg")

        def ask(prompt):
            asked.append(prompt)
            return {"captions": ["Dpt info dorg ni rupanya", "Kejadian berpunca sbb", "Katanya ada orang"]}
        return ask, (lambda: None)
    api = Api()
    pages = [{"page_id": "1", "page_name": "Kaki Viral Media"}]
    item = {"id": "x", "url": "https://www.facebook.com/photo/?fbid=1", "profile": "deli", "comment_text": "Baca sini",
            "detail": {"video_text": "ai"}}
    pc = {"pages": "all", "branding": True}
    rec = lr.process_link(item, pc, pages, lr.Settings(), [], api, fetcher=no_video, ask_factory=ask_factory,
                          log=lambda *_: None)
    assert rec["status"] == "posted" and rec["detail"]["media"] == "image"
    url, posts, kw = api.sched[0]
    assert kw.get("media_type") == "image" and posts[0]["videoUrl"] == url
    assert all(ct == "image/jpeg" for _, ct in api.uploads) and kw.get("comment_image_url") is None
    assert "teks_video" not in asked[0]          # tulisan kuning MATI untuk gambar secara lalai
    assert "video_text" not in rec["detail"]


def test_not_image_keeps_video_error(monkeypatch):
    def no_video(*a, **k):
        raise lr.DownloadError("Video peribadi")
    monkeypatch.setattr(image_fetch, "fetch_image", lambda *a, **k: (_ for _ in ()).throw(image_fetch.NotImage("x")))
    with pytest.raises(lr.DownloadError, match="Video peribadi"):
        lr.process_link({"id": "y", "url": "https://x.com/v", "profile": "deli"}, {"pages": "all"},
                        [{"page_id": "1", "page_name": "A"}], lr.Settings(), [], Api(), fetcher=no_video,
                        log=lambda *_: None)


def test_video_data_detected():
    assert image_fetch.has_video_data('{"video_versions":[{"type":101,"url":"https://x/a.mp4"}]}')
    assert image_fetch.has_video_data('{"media_type":2}')
    assert not image_fetch.has_video_data('{"image_versions2":{"candidates":[]},"media_type":1}')
