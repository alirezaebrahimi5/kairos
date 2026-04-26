"use client";

/**
 * WYSIWYG rich-text editor for Docs, built on TipTap (ProseMirror
 * under the hood). Replaces the old textarea + live-markdown-preview
 * approach with an inline Google-Docs-style editor: you edit the
 * formatted text directly, no split view required.
 *
 * Content is round-tripped as HTML so the existing backend schema
 * (`Doc.content: str`) stays unchanged. Docs that already contain
 * plain markdown render as preformatted text on first load; users
 * can select and reformat, then the saved content becomes HTML.
 *
 * Keeps the editor instance stable across renders so typing never
 * resets the selection. The `value` prop is only pushed into the
 * editor when it changes externally (e.g. hydration or another
 * tab), not on every parent re-render.
 */

import { useEditor, EditorContent, type Editor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Link from "@tiptap/extension-link";
import Placeholder from "@tiptap/extension-placeholder";
import Underline from "@tiptap/extension-underline";
import TaskList from "@tiptap/extension-task-list";
import TaskItem from "@tiptap/extension-task-item";
import { useCallback, useEffect, useRef } from "react";

type RichDocEditorProps = {
  value: string;
  onChange: (html: string) => void;
  placeholder?: string;
};

function looksLikeHtml(input: string): boolean {
  return /<[a-z][\s\S]*?>/i.test(input);
}

function plainToHtml(input: string): string {
  if (!input) return "";
  const escaped = input
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
  // Preserve paragraph-ish breaks so existing markdown-authored docs
  // aren't flattened into one line on first open.
  return escaped
    .split(/\n{2,}/)
    .map((block) => `<p>${block.replace(/\n/g, "<br />")}</p>`)
    .join("");
}

export function RichDocEditor({
  value,
  onChange,
  placeholder,
}: RichDocEditorProps) {
  const editor = useEditor({
    extensions: [
      StarterKit.configure({
        heading: { levels: [1, 2, 3] },
        codeBlock: { HTMLAttributes: { class: "tt-code-block" } },
      }),
      Underline,
      Link.configure({
        openOnClick: false,
        autolink: true,
        HTMLAttributes: { rel: "noopener noreferrer", target: "_blank" },
      }),
      Placeholder.configure({
        placeholder: placeholder ?? "Start writing…",
      }),
      TaskList,
      TaskItem.configure({ nested: true }),
    ],
    content: looksLikeHtml(value) ? value : plainToHtml(value),
    editorProps: {
      attributes: {
        class: "tt-editor-content",
        spellcheck: "true",
      },
    },
    immediatelyRender: false,
    onUpdate({ editor }) {
      onChange(editor.getHTML());
    },
  });

  // If the underlying value changes externally (hydration finishing,
  // another tab writing the resource) reset the editor content — but
  // only when it genuinely differs from what we already show, so we
  // don't fight the user's cursor while they type.
  const lastSeen = useRef(value);
  useEffect(() => {
    if (!editor) return;
    if (value === lastSeen.current) return;
    lastSeen.current = value;
    const current = editor.getHTML();
    const next = looksLikeHtml(value) ? value : plainToHtml(value);
    if (current !== next) {
      editor.commands.setContent(next, false);
    }
  }, [value, editor]);

  if (!editor) {
    return (
      <div className="muted" style={{ padding: 12 }}>
        Loading editor…
      </div>
    );
  }

  return (
    <div className="tt-editor">
      <EditorToolbar editor={editor} />
      <EditorContent editor={editor} />
    </div>
  );
}

// ──────────────────────────────────────────────────────────────────
// Toolbar
// ──────────────────────────────────────────────────────────────────

function EditorToolbar({ editor }: { editor: Editor }) {
  const promptForLink = useCallback(() => {
    const prev = editor.getAttributes("link").href as string | undefined;
    const url = window.prompt("Link URL", prev ?? "https://");
    if (url === null) return;
    if (url === "") {
      editor.chain().focus().unsetLink().run();
      return;
    }
    editor.chain().focus().extendMarkRange("link").setLink({ href: url }).run();
  }, [editor]);

  return (
    <div className="tt-toolbar" role="toolbar" aria-label="Formatting">
      <Group>
        <TB
          label="Undo"
          onClick={() => editor.chain().focus().undo().run()}
          disabled={!editor.can().chain().focus().undo().run()}
        >
          ↶
        </TB>
        <TB
          label="Redo"
          onClick={() => editor.chain().focus().redo().run()}
          disabled={!editor.can().chain().focus().redo().run()}
        >
          ↷
        </TB>
      </Group>

      <Group>
        <select
          aria-label="Paragraph style"
          className="tt-select"
          value={currentBlock(editor)}
          onChange={(e) => applyBlock(editor, e.target.value)}
        >
          <option value="paragraph">Normal text</option>
          <option value="h1">Heading 1</option>
          <option value="h2">Heading 2</option>
          <option value="h3">Heading 3</option>
          <option value="blockquote">Quote</option>
          <option value="codeBlock">Code block</option>
        </select>
      </Group>

      <Group>
        <TB
          label="Bold (⌘B)"
          active={editor.isActive("bold")}
          onClick={() => editor.chain().focus().toggleBold().run()}
        >
          <b>B</b>
        </TB>
        <TB
          label="Italic (⌘I)"
          active={editor.isActive("italic")}
          onClick={() => editor.chain().focus().toggleItalic().run()}
        >
          <i>I</i>
        </TB>
        <TB
          label="Underline (⌘U)"
          active={editor.isActive("underline")}
          onClick={() => editor.chain().focus().toggleUnderline().run()}
        >
          <u>U</u>
        </TB>
        <TB
          label="Strikethrough"
          active={editor.isActive("strike")}
          onClick={() => editor.chain().focus().toggleStrike().run()}
        >
          <s>S</s>
        </TB>
        <TB
          label="Inline code"
          active={editor.isActive("code")}
          onClick={() => editor.chain().focus().toggleCode().run()}
        >
          {"</>"}
        </TB>
      </Group>

      <Group>
        <TB
          label="Bulleted list"
          active={editor.isActive("bulletList")}
          onClick={() => editor.chain().focus().toggleBulletList().run()}
        >
          •
        </TB>
        <TB
          label="Numbered list"
          active={editor.isActive("orderedList")}
          onClick={() => editor.chain().focus().toggleOrderedList().run()}
        >
          1.
        </TB>
        <TB
          label="Checklist"
          active={editor.isActive("taskList")}
          onClick={() => editor.chain().focus().toggleTaskList().run()}
        >
          ☑
        </TB>
      </Group>

      <Group>
        <TB label="Link" active={editor.isActive("link")} onClick={promptForLink}>
          🔗
        </TB>
        <TB
          label="Horizontal rule"
          onClick={() => editor.chain().focus().setHorizontalRule().run()}
        >
          —
        </TB>
        <TB
          label="Clear formatting"
          onClick={() =>
            editor.chain().focus().unsetAllMarks().clearNodes().run()
          }
        >
          ⌫
        </TB>
      </Group>
    </div>
  );
}

function currentBlock(editor: Editor): string {
  if (editor.isActive("heading", { level: 1 })) return "h1";
  if (editor.isActive("heading", { level: 2 })) return "h2";
  if (editor.isActive("heading", { level: 3 })) return "h3";
  if (editor.isActive("blockquote")) return "blockquote";
  if (editor.isActive("codeBlock")) return "codeBlock";
  return "paragraph";
}

function applyBlock(editor: Editor, value: string): void {
  const chain = editor.chain().focus();
  switch (value) {
    case "h1":
      chain.setHeading({ level: 1 }).run();
      return;
    case "h2":
      chain.setHeading({ level: 2 }).run();
      return;
    case "h3":
      chain.setHeading({ level: 3 }).run();
      return;
    case "blockquote":
      chain.setBlockquote().run();
      return;
    case "codeBlock":
      chain.setCodeBlock().run();
      return;
    default:
      chain.setParagraph().run();
  }
}

function Group({ children }: { children: React.ReactNode }) {
  return <div className="tt-group">{children}</div>;
}

function TB({
  children,
  label,
  onClick,
  active,
  disabled,
}: {
  children: React.ReactNode;
  label: string;
  onClick: () => void;
  active?: boolean;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      className={`tt-btn${active ? " is-active" : ""}`}
      aria-label={label}
      title={label}
      aria-pressed={active ? "true" : "false"}
      onClick={onClick}
      disabled={disabled}
    >
      {children}
    </button>
  );
}
