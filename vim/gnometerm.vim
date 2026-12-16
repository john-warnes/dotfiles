"=================================================================
" Gnome-Terminal ONLY {
"=================================================================
" <F8> cycle though mono powerline fonts
let g:powerlineFonts= [
            \'DejaVu Sans Mono for Powerline',
            \'Droid Sans Mono for Powerline',
            \'Droid Sans Mono Dotted for Powerline',
            \'Droid Sans Mono Slashed for Powerline',
            \'Fria Mono for Powerline',
            \'Go Mono for Powerline',
            \'Hack',
            \'Inconsolata for Powerline',
            \'Inconsolata-dz for Powerline',
            \'Inconsolata-g for Powerline',
            \'Literation Mono Powerline',
            \'Monofur for Powerline',
            \'Noto Mono for Powerline',
            \'NovaMono for Powerline',
            \'Roboto Mono for Powerline',
            \'Space Mono for Powerline',
            \'Ubuntu Mono derivative Powerline',
            \]

let g:font='DejaVu Sans Mono for Powerline'
let g:fontsize='11'

if has('gui_running')
    set guifont=DejaVu\ Sans\ Mono\ for\ Powerline
endif

function! GnomeTermSetFont()
    if !executable('dconf')
        return
    endif
    " Use the default gnome-terminal profile (was hard-coded to one machine's UUID)
    " Strip quotes/whitespace (not trim(): that needs Vim 8.0.1630+)
    let l:profile = substitute(system('dconf read /org/gnome/terminal/legacy/profiles:/default'), "^['[:space:]]*\\|['[:space:]]*$", '', 'g')
    if empty(l:profile)
        " 'default' is unset when there is only one profile: use the first one listed
        let l:listed = filter(systemlist('dconf list /org/gnome/terminal/legacy/profiles:/'), 'v:val =~# "^:.*/$"')
        if empty(l:listed)
            return
        endif
        let l:profile = l:listed[0][1:-2]
    endif
    call system('dconf write /org/gnome/terminal/legacy/profiles:/:' . l:profile . '/font '
                \ . shellescape("'" . g:font . ' ' . g:fontsize . "'"))
endfunction

function! GnomeTermCycleFont()
    call add(g:powerlineFonts, g:font)
    let g:font = get(g:powerlineFonts,0,'mono')
    let g:powerlineFonts=g:powerlineFonts[1:]
    call GnomeTermSetFont()
    echom g:font
endfunction

" Cycle fonts with Gnome Terminal
nnoremap <F8> :call GnomeTermCycleFont()<CR>
"} ===
