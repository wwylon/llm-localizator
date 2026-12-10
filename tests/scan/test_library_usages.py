"""Key references for i18next, vue-i18n, svelte-i18n, Laravel, WordPress and Hugo (ADR-180)."""

from __future__ import annotations

from llm_localizator.ops.unused import unused_keys
from llm_localizator.scan.library_usages import library_usages


def _keys(rel: str, text: str) -> list[tuple[str, str]]:
    return [(ns, key) for _, ns, key in library_usages(rel, text.splitlines())]


def test_i18next_namespace_prefix_and_trans_component():
    text = """const { t } = useTranslation(['common', 'auth']);
t('logout'); t("auth:signIn"); i18n.t('errors.notFound');
<Trans i18nKey="welcome.body" />
t(`plain`); t(`dyn.${id}`); format('x'); obj.t('no');
"""
    assert _keys("src/App.tsx", text) == [
        ("common", "logout"), ("auth", "signIn"), ("common", "errors.notFound"), ("common", "welcome.body"),
        ("common", "plain"),
    ]


def test_several_namespaces_without_prefix_fall_back_to_the_full_key():
    text = "useTranslation('a'); useTranslation('b'); t('x.y')"
    assert _keys("src/A.jsx", text) == [("", "x.y")]


def test_vue_and_svelte():
    vue = '<p>{{ $t("nav.home") }}</p><i18n-t keypath="terms.body" /> {{ $tc(\'cart.items\', n) }}'
    assert _keys("src/App.vue", vue) == [("", "nav.home"), ("", "cart.items"), ("", "terms.body")]
    assert _keys("src/App.svelte", "<h1>{$_('page.title')}</h1>") == [("", "page.title")]


def test_laravel_and_wordpress():
    php = """<?php echo __('auth.failed'); trans_choice('cart.items', 3); ?>
@lang('nav.home')
<?php esc_html_e( 'Read more', 'my-theme' ); printf( _x( 'Post', 'verb', 'my-theme' ) ); ?>
<?php _n( '%d item', '%d items', $n, 'my-theme' ); $obj->__('skip'); ?>
"""
    assert _keys("resources/views/a.blade.php", php) == [
        ("", "auth.failed"), ("", "cart.items"), ("", "nav.home"),
        ("my-theme", "Read more"), ("my-theme", "verb\x04Post"), ("my-theme", "%d item"),
    ]


def test_hugo_templates():
    html = '<a>{{ T "home" }}</a> {{- i18n "readingTime" .ReadingTime }} {{ T $dynamic }}'
    assert _keys("layouts/index.html", html) == [("", "home"), ("", "readingTime")]


def test_unused_matches_full_keys_across_namespace_shapes():
    catalogue = {"auth": ["failed", "throttle"], "": ["nav.home", "nav.unused"]}
    used = {("", "auth.failed"), ("", "nav.home")}
    assert unused_keys(catalogue, used, []) == [("", "nav.unused"), ("auth", "throttle")]


def test_ngx_translate_pipe_and_service():
    html = """<h1>{{ 'home.title' | translate }}</h1><p>{{ "x.y"|translate:params }}</p>"""
    assert _keys("src/app/a.component.html", html) == [("", "home.title"), ("", "x.y")]
    ts = "this.translate.instant('errors.save'); translateService.get(\"nav.home\"); other.get('no');"
    assert _keys("src/app/a.component.ts", ts) == [("", "errors.save"), ("", "nav.home")]


def test_lingui_tagged_templates_and_trans_children():
    text = ('import { t } from "@lingui/core/macro";\n'
            "t`Open settings`; msg`Saved`; t`Hi ${name}`; <Trans>Welcome  back</Trans> <Trans>{x}</Trans>")
    assert _keys("src/App.jsx", text) == [("", "Open settings"), ("", "Saved"), ("", "Welcome back")]
    # Without a Lingui import a tagged template is not a message: html`…`, css`…`, stray backticks.
    assert _keys("src/a.js", "const x = t`, `;") == []


def test_paraglide_message_functions():
    text = ('import { m } from "./paraglide/messages.js";\n'
            'm.greeting(); m["nav-home"](); item.m.no(); m.count({ n })')
    assert _keys("src/App.svelte", text) == [("", "greeting"), ("", "count"), ("", "nav-home")]
    # Any other ``m`` (a Mithril mount, a Map) is not Paraglide.
    assert _keys("src/app.js", "m.mount(root); m.setAttribute('x', 1);") == []


def test_symfony_twig_and_translator():
    twig = "{{ 'nav.home'|trans }} {{ 'save'|trans({}, 'admin') }}"
    assert _keys("templates/a.html.twig", twig) == [("messages", "nav.home"), ("admin", "save")]
    php = "<?php $translator->trans('flash.ok'); $this->translator->trans('t', ['%n%' => 1], 'admin'); ?>"
    assert _keys("src/Controller/A.php", php) == [("messages", "flash.ok"), ("admin", "t")]


def test_jekyll_data_and_ghost_helper():
    html = "{{ site.data.i18n[page.lang].nav.home }} {{ site.data.i18n[site.lang].greeting }}"
    assert _keys("_layouts/default.html", html) == [("", "nav.home"), ("", "greeting")]
    hbs = """{{t "Read more"}} {{t 'Latest posts'}} {{title}}"""
    assert _keys("default.hbs", hbs) == [("", "Read more"), ("", "Latest posts")]
