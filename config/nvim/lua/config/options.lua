-- Options are automatically loaded before lazy.nvim startup
-- Default options that are always set: https://github.com/LazyVim/LazyVim/blob/main/lua/lazyvim/config/options.lua
-- Add any additional options here
--

-- Disable all Snacks animations (scroll, indent, dim, and others).
vim.g.snacks_animate = false

vim.opt.wrap = true
vim.opt.linebreak = true
vim.opt.breakindent = true

-- Reload unmodified buffers when checktime detects external changes.
vim.opt.autoread = true
