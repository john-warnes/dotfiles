" =================================================================
"  plugins.vim - minpac plugin list shared by Vim 8+ and Neovim
"  Sourced from vimrc. Requires Vim 8.0+ (+job +packages) or Neovim.
" =================================================================
if !has('nvim') && !( has('job') && has('packages') )
    finish
endif

" Use .vim even on windows / in Neovim
set packpath^=~/.vim

" Try to load minpac (installed by DotSetup.py)
silent! packadd minpac

if exists('g:loaded_minpac')
    " Initialize plugin system
    call minpac#init()

    " minpac must have {'type': 'opt'} so that it can be loaded with `packadd`.
    call minpac#add('k-takata/minpac', {'type': 'opt'})

    " Important Plugins
    " jvim: full clone (depth 0) so fixes can be committed and pushed from
    " ~/.vim/pack/minpac/start/jvim (see README "Working on jvim")
    call minpac#add('john-warnes/jvim', {'depth': 0})
    call minpac#add('morhetz/gruvbox')     " Color Scheme

    " More Plugins
    call minpac#add('christoomey/vim-tmux-navigator') " tmux integration
    call minpac#add('godlygeek/tabular')              " Text alignment tool
    call minpac#add('lifepillar/vim-mucomplete')      " Builtin chainable autocomplete

    " Load the plugins right now.
    " Plugins need to be added to runtimepath before helptags can be generated.
    packloadall

    " Load all of the helptags now, after plugins have been loaded.
    " All messages and errors will be ignored.
    silent! helptags ALL

    " Define user commands for updating/cleaning the plugins.
    " Each of them loads minpac, reloads .vimrc to register the
    " information of plugins, then performs the task.
    command! PackUpdate packadd minpac | source $MYVIMRC | call minpac#update() | packloadall | silent! helptags ALL
    command! PackClean  packadd minpac | source $MYVIMRC | call minpac#clean()
else
    echom "ERROR loading minpac"
endif
