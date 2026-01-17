# Vulpix Frontend - Visual Guide

## 🎨 UI Screens

### Screen 1: Landing Page (`/`)

**URL**: `http://localhost:3000`

**Layout**:
```
┌─────────────┬────────────────────────────────────────────┐
│             │  Jane Doe                    About   Docs  │
│  Sidebar    ├────────────────────────────────────────────┤
│             │                                            │
│ • New       │              [Background Image]            │
│   Project   │                                            │
│ • Search    │                 Vulpix                     │
│             │     Do whatever you want to with data.     │
│ Platform    │                                            │
│ - Data      │  ┌──────────────────────────────────────┐  │
│   Sources   │  │ Generate a dataset calculating...    │  │
│ - Pipelines │  │ [📎]                            [→]  │  │
│ - Dashboards│  └──────────────────────────────────────┘  │
│             │                                            │
│ Management  │     Try out these dataset prompts          │
│ - Governance│  [Generate] [Process] [Secure] ...         │
│ - Settings  │                                            │
│             │  ┌──────────────────────────────────────┐  │
│ Chats       │  │ • Synthetic Data Generation      →   │  │
│ (empty)     │  │ • LLM-Powered Transformations    →   │  │
│             │  │ • Schema Inference               →   │  │
│ Datasets    │  └──────────────────────────────────────┘  │
│ (empty)     │                                            │
│             │                                            │
│ [JD]        │                                            │
│ Jane Doe    │                                            │
└─────────────┴────────────────────────────────────────────┘
```

**Key Features**:
- Large "Vulpix" heading (Syne font, 7xl)
- Tagline below
- Background image with low opacity
- Chat input with attach button
- Prompt suggestions with category tabs
- Empty sidebar sections

---

### Screen 2: Chat Page (`/chat`)

**URL**: `http://localhost:3000/chat?id=<conversation_id>`

**Layout**:
```
┌─────────────┬────────────────────────────────────────────┐
│             │  Jane Doe / Introduction to Synthetic Data │
│  Sidebar    ├────────────────────────────────────────────┤
│             │                                            │
│ • New       │  ┌──┐                                      │
│   Project   │  │🔷│ Hi, I'm Vulpix.                     │
│ • Search    │  └──┘                                      │
│             │      I'm here to help you manage the       │
│ Platform    │      entire data lifecycle...              │
│ - Data      │                                            │
│   Sources   │                                            │
│ - Pipelines │                                  ┌───┐     │
│ - Dashboards│      Hi what is synthetic data?  │JD │     │
│             │                                  └───┘     │
│ Management  │                                            │
│ - Governance│  ┌──┐                                      │
│ - Settings  │  │🔷│ Synthesizing 10,000 rows...         │
│             │  └──┘ [• • •]                              │
│ Chats       │                                            │
│ ✓ Intro to  │                                            │
│   Synthetic │                                            │
│             │                                            │
│ Datasets    ├────────────────────────────────────────────┤
│ (empty)     │  ┌──────────────────────────────────────┐  │
│             │  │ Ask Vulpix...                        │  │
│ [JD]        │  │ [📎]                            [→]  │  │
│ Jane Doe    │  └──────────────────────────────────────┘  │
└─────────────┴────────────────────────────────────────────┘
```

**Key Features**:
- Conversation title in header
- Welcome message from Vulpix
- User messages on right (purple)
- Assistant messages on left (with icon)
- Loading animation
- Sticky input at bottom
- Conversation appears in sidebar

---

## 🎨 Component Details

### Sidebar
- **Width**: 256px (w-64)
- **Background**: Light gray (#f8f8f8) / Dark (#1a1a1a)
- **Sections**:
  - Top: New Project, Search
  - Platform: Data Sources, Pipelines, Dashboards
  - Management: Governance, Settings
  - Chats: Dynamic conversation list
  - Datasets: Dynamic dataset list
  - Bottom: User profile

### Header
- **Height**: 64px (h-16)
- **Left**: Breadcrumb (User → Page)
- **Right**: About, Docs links

### Chat Input
- **Max Height**: 3 lines (~72px)
- **Features**:
  - Auto-expand on type
  - Attach files button (left)
  - Send button (right)
  - Rounded corners (rounded-2xl)
  - Focus ring (accent color)

### Message Bubble
- **User Messages**:
  - Align: Right
  - Color: Accent purple
  - Avatar: Initials (JD)
  - Border radius: rounded-2xl + rounded-tr-sm

- **Assistant Messages**:
  - Align: Left
  - Color: Gray background
  - Avatar: Genuity icon
  - Border radius: rounded-2xl + rounded-tl-sm

### Prompt Suggestions
- **Category Tabs**:
  - Generate (Sparkles icon)
  - Process (Cog icon)
  - Secure (Shield icon)
  - Analyze (Chart icon)
  - Connect (Link icon)

- **Prompt List**:
  - Hover effects
  - Arrow indicator
  - Copy prompt section

---

## 🎨 Color Palette

### Light Mode
- Background: `#ffffff`
- Foreground: `#171717`
- Sidebar: `#f8f8f8`
- Border: `#e5e5e5`
- Accent: `#6366f1` (Indigo)
- Accent Hover: `#4f46e5`

### Dark Mode
- Background: `#0a0a0a`
- Foreground: `#ededed`
- Sidebar: `#1a1a1a`
- Border: `#2a2a2a`

---

## 📐 Typography Scale

### Headings (Syne)
- Hero: `text-7xl font-bold` (72px)
- Page Title: `text-2xl font-semibold` (24px)
- Section: `text-lg font-semibold` (18px)

### Body (Manrope)
- Default: `text-sm` (14px)
- Small: `text-xs` (12px)
- Large: `text-base` (16px)

---

## 🔄 User Flows

### Flow 1: Send First Message
1. User lands on `/`
2. Types message in input
3. Clicks send or presses Enter
4. Navigates to `/chat?id=<new_id>`
5. Sees welcome message
6. User message appears
7. Loading animation shows
8. (Backend will add AI response)

### Flow 2: Continue Conversation
1. User on `/chat` page
2. Types message
3. Message added to history
4. Loading animation
5. (Backend will add AI response)

### Flow 3: New Chat
1. User clicks "New Project"
2. Navigates to `/`
3. Can start fresh conversation

### Flow 4: Select Previous Chat
1. User clicks conversation in sidebar
2. Navigates to `/chat?id=<conversation_id>`
3. Sees conversation history

---

## 🎯 Interaction States

### Chat Input
- **Default**: Gray border, white background
- **Focus**: Accent ring, border highlight
- **Typing**: Expands up to 3 lines
- **Disabled**: Opacity 50%, cursor not-allowed

### Buttons
- **Default**: Subtle background
- **Hover**: Darker background, smooth transition
- **Active**: Accent color, white text
- **Disabled**: Opacity 40%, no pointer

### Sidebar Items
- **Default**: Transparent
- **Hover**: Black/white 5% overlay
- **Active**: Accent background, white text

---

## 📱 Responsive Breakpoints

Currently optimized for desktop (1920px).

**TODO for mobile**:
- Collapsible sidebar
- Hamburger menu
- Stacked layout
- Touch-friendly targets

---

## ✨ Animations

### Implemented
- ✅ Loading dots (bounce animation)
- ✅ Hover transitions (200ms)
- ✅ Focus rings (smooth)
- ✅ Auto-scroll (smooth behavior)

### Could Add
- Page transitions
- Message slide-in
- Sidebar collapse/expand
- Toast notifications

---

## 🎨 Design Tokens Reference

```css
/* Colors */
--background: #ffffff
--foreground: #171717
--sidebar-bg: #f8f8f8
--border-color: #e5e5e5
--accent: #6366f1
--accent-hover: #4f46e5

/* Fonts */
--font-syne: Syne
--font-manrope: Manrope

/* Spacing */
--sidebar-width: 256px
--header-height: 64px
--input-max-height: 72px
```

---

## 🖼️ Assets

### Background Image
- **File**: `public/vulpix-bg.png`
- **Usage**: Landing page background
- **Style**: Geometric network pattern
- **Opacity**: 10% (via Tailwind)

### Favicon
- **File**: `public/genuity-favicon.png`
- **Usage**: Browser tab icon, assistant avatar
- **Style**: Geometric hexagon design
- **Colors**: Blue/purple gradient

---

This visual guide provides a complete reference for the Vulpix frontend UI implementation.
