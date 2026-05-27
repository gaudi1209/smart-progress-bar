"use client";

interface Props {
  onPlay: () => void;
  onPrevChapter: () => void;
  onNextChapter: () => void;
  onSave: () => void;
  onTrim: () => void;
  playing: boolean;
  currentChapter: number;
  totalChapters: number;
}

export default function VideoToolbar({
  onPlay, onPrevChapter, onNextChapter, onSave, onTrim,
  playing, currentChapter, totalChapters,
}: Props) {
  return (
    <div style={{
      display: "flex",
      alignItems: "center",
      gap: 10,
      padding: "10px 16px",
      background: "#fefefe",
      border: "1px solid #e8e6e1",
      borderRadius: 6,
    }}>
      <button className="btn btn-outline" style={{ fontSize: 13, padding: "6px 12px" }} onClick={onPrevChapter}>
        上一章节
      </button>
      <button className="btn btn-primary" style={{ fontSize: 13, padding: "6px 16px" }} onClick={onPlay}>
        {playing ? "暂停" : "播放"}
      </button>
      <button className="btn btn-outline" style={{ fontSize: 13, padding: "6px 12px" }} onClick={onNextChapter}>
        下一章节
      </button>
      <span style={{ fontSize: 13, color: "#9a9895", marginLeft: 8 }}>
        章节 {currentChapter + 1} / {totalChapters}
      </span>
      <div style={{ flex: 1 }} />
      <button className="btn btn-success" style={{ fontSize: 13, padding: "6px 12px" }} onClick={onSave}>
        保存视频
      </button>
      <button className="btn btn-outline" style={{ fontSize: 13, padding: "6px 12px" }} onClick={onTrim}>
        按章节删减
      </button>
    </div>
  );
}
