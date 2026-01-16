# Vulpix Frontend

Production-ready frontend UI for the Vulpix data platform.

## 🎯 Overview

This is a **frontend-only** implementation built with Next.js, TypeScript, and Tailwind CSS. It provides a complete UI shell with:

- Landing page with hero section and prompt suggestions
- Active chat/conversation interface
- Sidebar navigation with conversation history
- Professional chatbot UX with auto-expanding input
- Responsive design with dark mode support

## 🛠️ Tech Stack

- **Framework**: Next.js 16 (App Router)
- **Language**: TypeScript
- **Styling**: Tailwind CSS v4
- **Icons**: lucide-react
- **Fonts**: 
  - Syne (headings)
  - Manrope (body text)

## 📁 Project Structure

```
webapp/
├── app/
│   ├── layout.tsx          # Root layout with fonts
│   ├── page.tsx            # Landing page
│   ├── chat/
│   │   └── page.tsx        # Active conversation screen
│   └── globals.css         # Global styles & design tokens
├── components/
│   ├── sidebar/
│   │   └── Sidebar.tsx     # Navigation sidebar
│   ├── header/
│   │   └── Header.tsx      # Page header
│   └── chat/
│       ├── ChatInput.tsx   # Message input component
│       ├── MessageBubble.tsx # Chat message display
│       └── PromptSuggestions.tsx # Prompt categories & suggestions
├── lib/
│   └── types.ts            # TypeScript type definitions
└── public/
    ├── vulpix-bg.png       # Background image
    └── genuity-favicon.png # App icon
```

## 🚀 Getting Started

### Prerequisites

- Node.js 18+ and npm

### Installation

```bash
cd webapp
npm install
```

### Development

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

### Build

```bash
npm run build
npm start
```

## 🎨 Design Features

### Landing Page (`/`)

- **Hero Section**: Large "Vulpix" heading with tagline
- **Background**: Subtle geometric pattern (vulpix-bg.png)
- **Chat Input**: Auto-expanding textarea (max 3 lines)
- **Prompt Suggestions**: Categorized prompts (Generate, Process, Secure, Analyze, Connect)
- **Sidebar**: Empty state for conversations and datasets

### Chat Page (`/chat`)

- **Welcome Message**: Introduction to Vulpix capabilities
- **Message Bubbles**: 
  - User messages (right, purple accent)
  - Assistant messages (left, with Genuity icon)
- **Loading State**: "Synthesizing 10,000 rows..." animation
- **Sticky Input**: Always visible at bottom
- **Auto-scroll**: Automatically scrolls to latest message

### Sidebar

- **New Project** button
- **Search** input
- **Platform Section**: Data Sources, Pipelines, Dashboards
- **Management Section**: Governance, Settings
- **Chats Section**: Conversation history (populated dynamically)
- **Your Datasets**: Dataset list (empty initially)
- **User Profile**: At bottom with avatar

### Header

- **Breadcrumb**: User name → Page title
- **Links**: About, Docs

## 🎯 Key Components

### ChatInput

- Auto-expanding textarea (max 3 lines)
- Attach files button (left)
- Send button (right)
- Disabled state support
- Enter to send, Shift+Enter for new line

### MessageBubble

- Different styles for user/assistant
- Loading animation for assistant
- Avatar display
- Timestamp support

### PromptSuggestions

- Category tabs with icons
- Prompt list with hover effects
- Copy prompt functionality
- Sample prompt preview

## 🔧 Configuration

### Fonts

Configured in `app/layout.tsx`:
- Syne: `--font-syne` (headings)
- Manrope: `--font-manrope` (body)

Usage:
```tsx
className="font-heading"  // Uses Syne
className="font-body"     // Uses Manrope
```

### Design Tokens

Defined in `app/globals.css`:
```css
--background
--foreground
--sidebar-bg
--border-color
--accent
--accent-hover
```

### Dark Mode

Automatically adapts to system preference via CSS media queries.

## 📝 State Management

Currently using React `useState` for local state:
- Conversations list
- Current conversation
- Messages
- Loading states

**Note**: This will be replaced with proper state management when backend is integrated.

## 🚫 What's NOT Included (By Design)

- ❌ Backend API calls
- ❌ Authentication logic
- ❌ Real data persistence
- ❌ Orchestrator integration
- ❌ Mock servers
- ❌ Hardcoded production data

## 🔜 Next Steps (Backend Integration)

When backend is ready:

1. **Replace placeholder data** with API calls
2. **Add authentication** flow
3. **Connect to orchestrator** for AI responses
4. **Implement real-time** message streaming
5. **Add dataset management** functionality
6. **Persist conversations** to database

## 🎨 Typography Guidelines

- **Page Titles**: Syne, 4xl-7xl, bold
- **Headings**: Syne, xl-2xl, semibold
- **Body Text**: Manrope, sm-base, normal
- **Labels**: Manrope, xs-sm, medium
- **Chat Messages**: Manrope, sm

## 🐛 Known Issues

None currently. This is a clean frontend implementation ready for backend integration.

## 📄 License

Part of the Vulpix project.
