<!DOCTYPE html>
{#-#}
{#- this is a Jinja template; iiif.tpl, video.tpl and pdf.tpl extend it #}
{#-#}
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width">
    <link rel="stylesheet" href="{{ pico_css_url }}">
    <title>{{ title | e }}</title>
    <script type="module" src="https://media.library.caltech.edu/cl-webcomponents/footer-global-lite.js"></script>
    {% block head_assets %}{% endblock %}
    <style>/* reset progressive block spacing */
      @media (min-width: 1536px) {
        body > footer, body > header, body > main, section {
          --pico-block-spacing-vertical: calc(var(--pico-spacing) * 2);
        }
      }
      @media (min-width: 1280px) {
        body > footer, body > header, body > main, section {
          --pico-block-spacing-vertical: calc(var(--pico-spacing) * 2);
        }
      }
      @media (min-width: 1024px) {
        body > footer, body > header, body > main, section {
          --pico-block-spacing-vertical: calc(var(--pico-spacing) * 2);
        }
      }
      @media (min-width: 768px) {
        body > footer, body > header, body > main, section {
          --pico-block-spacing-vertical: calc(var(--pico-spacing) * 2);
        }
      }
      @media (min-width: 576px) {
        body > footer, body > header, body > main, section {
          --pico-block-spacing-vertical: calc(var(--pico-spacing) * 2);
        }
      }
    </style>
    {% block head_styles %}{% endblock %}
    <style>/* header with logo and menu */
      body > header > nav {
        flex-wrap: wrap;
      }
      @media (min-width: 992px) {
        body > header > nav {
          flex-wrap: nowrap;
        }
        body > header > nav > ul:first-of-type > li {
          width: 480px;
        }
      }
      body > header > nav > ul {
        align-items: flex-end;
      }
      body > header > nav > ul:first-of-type > li > svg {
        /* for focus & hover outline */
        overflow: visible;
      }
      body > header > nav > ul:first-of-type > li > svg > a > rect {
        /* for focus & hover outline */
        transition: fill var(--pico-transition), stroke var(--pico-transition);
      }
      body > header > nav > ul:first-of-type > li > svg > a:focus-visible > rect {
        /* for focus outline */
        stroke: var(--pico-primary-focus);
        stroke-width: calc(var(--pico-outline-width) * 1.5);
      }
      body > header > nav > ul:first-of-type > li > svg > a:hover > rect {
        fill: var(--pico-primary-focus);
      }
      body > header > nav > ul:first-of-type > li > svg > a:first-of-type > path {
        fill: #ff6c0c;
        transition: fill var(--pico-transition);
      }
      body > header > nav > ul:first-of-type > li > svg > a:first-of-type:hover > path {
        fill: var(--pico-h1-color);
      }
      body > header > nav > ul:first-of-type > li > svg > a:last-of-type > path {
        fill: var(--pico-h1-color);
        stroke: var(--pico-h1-color);
      }
      body > header > nav > ul:last-child {
        margin-inline-start: auto;
      }
      body > header > nav > ul:last-child > li :where(a, [role="link"]) {
        border-radius: 0;
      }
    </style>
    <style>/* footer: the global lite footer runs to the bottom edge */
      body > footer {
        padding-bottom: 0;
      }
    </style>
    <style>/* content */
      :root {
        --pico-nav-breadcrumb-divider: "/";
      }
      hgroup h1 {
        margin-block-end: var(--pico-typography-spacing-vertical);
      }
      hgroup nav li a {
        color: var(--pico-muted-color);
      }
      hgroup nav li a:is([aria-current], :hover, :active, :focus) {
        --pico-color: var(--pico-muted-hover);
        --pico-underline: var(--pico-muted-hover-underline);
        --pico-text-decoration: underline;
      }
      hgroup nav li:last-child a svg {
        height: 0.8em;
      }
      #manifest {
        border: var(--pico-outline-width) solid transparent;
        display: inline-block;
      }
      #manifest:hover {
        background-color: rgba(40, 115, 171, 0.25); /* translucent blue in IIIF logo */
      }
    </style>
    <style>/* helpers */
      /* bootstrap */
      .visually-hidden {
        border: 0 !important;
        clip: rect(0, 0, 0, 0) !important;
        display: inline-block !important;
        height: 1px !important;
        overflow: hidden !important;
        padding: 0 !important;
        white-space: nowrap !important;
        width: 1px !important;
      }
      /* https://stackoverflow.com/a/48693294 */
      .svg-underline {
        display: inline-block;
        overflow: hidden;
        position: relative;
        vertical-align: bottom;
      }
      a:hover .svg-underline::after {
        content: "\00A0";
        letter-spacing: 9999px;
        position: absolute;
        right: 0;
        left: 0;
        bottom: 0;
        top: 0;
        text-decoration: underline;
      }
    </style>
    <style>/* colors */
      /* Orange color for light color scheme (Default) */
      /* Can be forced with data-theme="light" */
      [data-theme=light],
      :root:not([data-theme=dark]) {
        --pico-text-selection-color: rgba(244, 93, 44, 0.25);
        --pico-primary: #bd3c13;
        --pico-primary-background: #d24317;
        --pico-primary-underline: rgba(189, 60, 19, 0.5);
        --pico-primary-hover: #942d0d;
        --pico-primary-hover-background: #bd3c13;
        --pico-primary-focus: rgba(244, 93, 44, 0.25);
        --pico-primary-inverse: #fff;
      }
      /* Orange color for dark color scheme (Auto) */
      /* Automatically enabled if user has Dark mode enabled */
      @media only screen and (prefers-color-scheme: dark) {
        :root:not([data-theme]) {
          --pico-text-selection-color: rgba(245, 107, 61, 0.1875);
          --pico-primary: #f56b3d;
          --pico-primary-background: #d24317;
          --pico-primary-underline: rgba(245, 107, 61, 0.5);
          --pico-primary-hover: #f8a283;
          --pico-primary-hover-background: #e74b1a;
          --pico-primary-focus: rgba(245, 107, 61, 0.25);
          --pico-primary-inverse: #fff;
        }
      }
      /* Orange color for dark color scheme (Forced) */
      /* Enabled if forced with data-theme="dark" */
      [data-theme=dark] {
        --pico-text-selection-color: rgba(245, 107, 61, 0.1875);
        --pico-primary: #f56b3d;
        --pico-primary-background: #d24317;
        --pico-primary-underline: rgba(245, 107, 61, 0.5);
        --pico-primary-hover: #f8a283;
        --pico-primary-hover-background: #e74b1a;
        --pico-primary-focus: rgba(245, 107, 61, 0.25);
        --pico-primary-inverse: #fff;
      }
    </style>
    <style>/* breadcrumbs */
      /* inspiration from bootstrap */
      nav[aria-label="breadcrumb"] ul {
        display: flex;
        flex-wrap: wrap;
        padding-block: var(--pico-nav-element-spacing-vertical);
      }
      nav[aria-label="breadcrumb"] ul li {
        padding-block: 0;
        padding-inline-end: 0;
      }
      nav[aria-label="breadcrumb"] ul li:not(:last-child)::after {
        width: 0;
        margin-inline-start: 0;
        content: "";
      }
      nav[aria-label="breadcrumb"] ul li + li::before {
        color: var(--pico-muted-color);
        content: var(--pico-nav-breadcrumb-divider);
        position: absolute;
      }
      nav[aria-label="breadcrumb"] ul li + li a {
        margin-inline-start: calc(var(--pico-nav-link-spacing-horizontal) * 1.25);
      }
    </style>
  </head>
  <body>
    <header class="container">
      <nav>
        <ul>
          <li>
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 148" width="100%" fill="transparent">
              <a href="https://www.caltech.edu/" aria-label="Caltech Home" role="link">
                <rect width="53%" height="120%" x="-1%" y="-10%"/>
                <path d="M121.6 45.3C115 16 93.6 1.5 66 1.5c-41.6 0-66 33.8-66 73 0 39 21.3 72.8 65.9 72.8 27.6 0 46.1-13.3 57.3-41.3L99.3 95C94.2 111.3 84 123.2 66 123.2c-27.8 0-39.3-24.6-39.3-48.8S38 25.7 65.9 25.7a30 30 0 0 1 30.5 26zm93 30c0-28.1-21.3-32.4-42.6-32.4-21.6 0-42 8.9-42 32l23.7 1c0-10.6 4.6-14.7 18.3-14.7 10.3 0 18.7 2.8 18.7 12.4v3c-6 2.1-17.1 4-25.7 5.9l-10 1.9c-14.5 3-30 11.5-30 30.9 0 19 15 30.8 33.7 30.8q18.3-.2 32-11.3c0 2.6.9 6.7 2.4 9.1h25.3c-1.4-2.2-3.8-6.5-3.8-16.6zm-23.9 33.3c0 12.7-14.2 18.2-25.2 18.2-8.6 0-15.4-5-15.4-12.4 0-9.4 7.4-11.8 16.3-13.7l13-2.6q6.6-1.2 11.3-3.6zm40.9 35.3h23.8V1.2h-23.8zm39.8-120.2v97.6c0 14.9 6.6 23.6 26.2 23.6 7.4 0 13.2-1 18.9-2.2v-19.5c-3.6.3-7.2 1.2-10.5 1.2-9.3 0-10.8-4.3-10.8-12.2V62.4h21.3V45.3h-21.3V0zm144.2 76.5c0-35.4-14.6-57.3-47.5-57.3-32 0-50.4 22.3-50.4 51.6 0 29.5 18.5 51.6 50.4 51.6 27 0 41.2-12.8 48.5-24.1l-20-11.7c-2.3 3.2-9.8 14-28.5 14a25 25 0 0 1-25.4-24.1zm-72.9-18.4a25 25 0 0 1 25.4-19.4 22.3 22.3 0 0 1 22.5 19.4zm173-10.8c-6-15-17.8-28.1-41.8-28.1-31.9 0-50.4 22.3-50.4 51.6 0 29.5 18.5 51.6 48.7 51.6 26.6 0 38-15.7 44.6-30.1l-20.2-10.7c-3.8 9-9.8 19-24 19-16.7 0-24.2-14.4-24.2-29.8s8.5-29.8 25.5-29.8a22 22 0 0 1 21 15.7zm7.3 73h23.8V93c0-12 5.5-27.2 23.4-27.2 12.1 0 17.6 5.8 17.6 19.5V144h23.7V78.6c0-28.7-19.2-35.7-36-35.7a35 35 0 0 0-28.3 12h-.4V1.2H523z" data-text="Caltech"/>
              </a>
              <a href="https://archives.caltech.edu/" aria-label="Caltech Archives &amp; Special Collections" role="link">
                <rect width="49%" height="120%" x="52%" y="-10%"/>
                <path d="M687.3 53.6h-19.6v-2.4q2.5-.1 4.3-.7t1.7-1.2l-.3-1.5-4-10.5H653a79 79 0 0 0-3.3 11q0 1.4 2 2 2.2.7 4.8 1v2.3h-17.7v-2.4q.9 0 2.2-.4a7 7 0 0 0 4.1-2.7q.8-.9 1.5-2.7A1865 1865 0 0 0 662 6h2.6l15.7 40.5 1.2 2.1q.6.8 1.7 1.6.8.5 2 .8l2 .3zm-19-19.3-7.1-18.2-7 18.2zm44.8-9.2q0 1.6-.8 3t-2.6 1.3-2.8-1a3 3 0 0 1-1-2l.1-1.4.2-1.2q-1.5 0-3.6 1.3-2.1 1.2-3.5 3.5v19q0 1.2.4 2 .5.6 1.4 1t2.1.5l2.3.3v2.2h-17.2v-2.2l3-.4q.9-.4 1.3-1 .5-.9.5-2V27.8a5 5 0 0 0-1.8-3.6l-1.5-.6-1.9-.2v-2.2l10.9-.7.5.4v4.7h.1q2.1-2.7 4.6-4.1t4.6-1.4q2 0 3.4 1.3a5 5 0 0 1 1.3 3.7M731 54.4q-7 0-11.1-4.7-4-4.6-4-12.6 0-3.5 1-6.5 1.1-3 3.2-5.4a15 15 0 0 1 11.3-5.2q4.8 0 7.9 2.3 3 2.3 3 6.2 0 1.7-.8 3-.9 1.2-2.6 1.2-2 0-3-1a3 3 0 0 1-1.1-2.2q0-1.5.3-3l.5-2.3a3 3 0 0 0-1.8-1.4q-1.1-.3-2.5-.4-1.5 0-3 .7t-2.8 2.5q-1.2 1.7-2 4.5a26 26 0 0 0-.8 6.7q0 6.2 2.8 10a8 8 0 0 0 7.1 4 9 9 0 0 0 5.4-1.6q2.2-1.5 4-4.7l2.2 1.4a17 17 0 0 1-5.8 6.2 14 14 0 0 1-7.4 2.3m51.2-.8h-16v-2.2l3.2-.4q.9-.4 1.4-1 .4-.9.4-2V31.2a8 8 0 0 0-1.6-5.4 5 5 0 0 0-4-1.9q-1.8 0-3.2.6t-2.7 1.3l-1.7 1.7-1 1.4v18.8q0 1 .5 1.8t1.4 1.1q.8.4 1.5.5l1.7.3v2.2h-16v-2.2l3-.4q.9-.4 1.4-1 .4-.9.4-2V10q0-1.2-.5-2.3a4 4 0 0 0-1.3-1.7q-.6-.4-2.1-.6l-2.5-.3v-2l12.1-.8.5.5v22.8h.1l2-2 2.4-1.8a13 13 0 0 1 6.8-1.8q4.3 0 6.7 2.8t2.3 8v17q0 1 .5 1.8.4.7 1.3 1.1l1.4.5 1.6.2zm19.9 0h-15.8v-2.2l3-.4q.9-.4 1.3-1 .5-.9.5-2V27.8a4 4 0 0 0-.5-2q-.5-.8-1.3-1.4-.6-.4-1.9-.7l-2.1-.3v-2.2l11.5-.7.5.4v26.7q0 1.1.4 2 .5.6 1.4 1a11 11 0 0 0 3 .8zm-4.2-46q0 1.8-1.2 3.3a4 4 0 0 1-6 0q-1.2-1.3-1.3-3 0-1.8 1.3-3.2 1.2-1.4 3-1.4a4 4 0 0 1 3 1.3q1.2 1.4 1.2 3m40.5 15.3q-1.6.3-2.8 1-1.5.9-2.3 3l-9.8 23-1.4 4h-2.6l-11.3-27.4a5 5 0 0 0-2.1-2.4q-1.5-.8-3-1v-2.2h15.1v2.3q-1 0-2.5.4t-1.5 1l.2.6.3 1 8 19.1 6.8-16.5.6-1.7q.3-.7.3-1.6 0-.6-.5-1l-1.3-.8-1.5-.5-1.2-.2v-2.1h12.5zm30.5 23a17 17 0 0 1-5.5 6.2q-3.5 2.3-8 2.3-3.9 0-6.9-1.4t-4.9-3.7a16 16 0 0 1-2.8-5.6q-1-3.2-1-6.7a20 20 0 0 1 4-11.8q1.9-2.4 4.7-3.8t6.3-1.4q3.6 0 6.1 1 2.5 1.2 4.1 3.2 1.5 1.8 2.3 4.3t.8 5.5v2.2h-21.7q0 3.1.6 5.8a14 14 0 0 0 2 4.6q1.3 2 3.3 3 2 1.2 5 1.2t5.1-1.4q2.1-1.5 4.1-5zm-7.4-12.5q0-1.9-.3-4t-1-3.5q-.8-1.6-2-2.5-1.5-1-3.5-1-3.4 0-5.8 3-2.3 2.9-2.5 8zm32.7 4.2q1.4 1.1 2.1 2.7a9 9 0 0 1 .7 3.8q0 4.5-3.4 7.4-3.3 3-8.8 3-2.8 0-5.2-1.1-2.4-1-3.5-1.9l-.6 2.2H873l-.3-11.4h2.3q.2 1.4 1 3 1 1.8 2.2 3.1 1.3 1.5 3 2.5 1.9 1 4.1 1 3.2 0 5-1.5a5 5 0 0 0 1.7-4.1 5 5 0 0 0-.6-2.4q-.6-1-1.6-1.8t-2.7-1.3q-1.5-.7-3.5-1.3l-3.5-1.2q-2-.9-3.3-2-1.5-1.1-2.3-2.8-1-1.6-1-4 0-4 3-6.8t8-2.7a16 16 0 0 1 7.2 1.6l.8-1.7h2.3l.5 10.5H893q-.6-3.5-3-5.7a8 8 0 0 0-5.6-2.2q-2.7 0-4.2 1.4-1.6 1.4-1.6 3.2 0 1.5.5 2.5t1.6 1.7q.9.7 2.5 1.3l3.7 1.3q2.1.6 4.1 1.6t3.2 2m70-11.5q-2 .2-4 .8a6 6 0 0 0-3 2q-.8.8-1.5 2.3L952 39q-1 2.1-2.6 4.2a47 47 0 0 0 6.5 6.1q1.3.8 3.8 1.3 2.4.6 4 .6v2.4H950l-5-5.7a38 38 0 0 1-5.4 4.7q-1.7 1-3.5 1.6-1.7.5-4 .5-2.5 0-5-.7a13 13 0 0 1-4.4-2.3q-1.9-1.5-3-3.9-1.3-2.4-1.3-5.7 0-4 2.2-7.4t8.1-7a61 61 0 0 1-4.2-6.2 11 11 0 0 1-.5-10 10 10 0 0 1 6.2-5.4 14 14 0 0 1 9.1.1q2.1.8 3.3 2.3 1.2 1.2 1.8 2.9t.6 3.3q0 4-2.5 6.8a23 23 0 0 1-6.8 5.2q3 4.2 6.1 7.7l5.7 6.8q2.3-3.6 3.5-6.7 1.2-3.2 1.2-5.5 0-1-1.5-1.7t-4.3-1.2v-2.3h17.7zm-23.5-10.8a8 8 0 0 0-1.5-5.1 5 5 0 0 0-4.2-1.8q-1.6 0-2.6.6t-1.8 1.6l-1 2-.2 1.9q0 2.2 1.2 4.6t3.7 5.6q3.4-1.9 4.9-4.1 1.5-2.3 1.5-5.3m2.6 30.7-7-8.6q-3.8-4.6-6.1-7.8-2.6 1.9-3.8 4.3a14 14 0 0 0-1.1 5.7q0 4.5 2.5 7.5t7 3q2.3 0 4.7-1a10 10 0 0 0 3.8-3m-270.6 63.1a11 11 0 0 1 2.2 3.6q.6 2 .7 4.6a13 13 0 0 1-4.6 10.3q-4.5 4-11.5 4-3 0-6.3-1-3-1-5.4-2.3l-1.4 2.4h-2.7l-.4-16h2.7q.8 2.9 1.9 5.3t3 4.5q1.6 2 4 3.1 2.3 1.2 5.3 1.2 2.3 0 4-.6a7 7 0 0 0 2.8-1.7q1-1 1.5-2.6a10 10 0 0 0-1-8.6 10 10 0 0 0-4.8-3.7l-9.7-4a16 16 0 0 1-6.2-4.6q-2.2-3-2.2-7.6 0-2.7 1-5a13 13 0 0 1 3.2-4.1q2-1.7 4.5-2.7 2.7-1 5.5-1 3.3 0 5.8 1 2.6 1 4.7 2.3l1.4-2.2h2.6l.3 15.6h-2.7l-1.6-5.2q-.9-2.3-2.4-4.4-1.5-2-3.5-3-2-1.2-5-1.2-3.1 0-5.4 2a6 6 0 0 0-2.2 5q0 3 1.4 5 1.5 2 4.2 3.3l4.7 2a73 73 0 0 1 8.4 3.8q1.8 1 3.2 2.5m37.8-7.2a17 17 0 0 1 3 5.4 21 21 0 0 1-.2 14q-1.3 3.3-3.4 5.5a16 16 0 0 1-5 3.5q-2.7 1.2-5.7 1.2t-4.9-.6-3-1.6h-.3v9.8q0 1.2.5 2t1.4 1.2l2.3.6 2.4.3v2.2h-18.3v-2.2l3.7-.5q1-.3 1.4-1.2t.4-2v-34.7a4 4 0 0 0-1.8-3.4q-.6-.5-1.6-.6l-2-.3v-2.2l11-.7.5.4v3.7h.3q1.7-2 4.3-3.3a11 11 0 0 1 5-1.3q3.1 0 5.6 1.3 2.6 1.3 4.4 3.5m-5.4 23.5a15 15 0 0 0 2-4.8 27 27 0 0 0 0-11q-.5-2.6-1.6-4.5a9 9 0 0 0-3-3.1 8 8 0 0 0-4.3-1.2q-2.5 0-4.2 1-1.8 1.1-3 2.6v19.4q.3.9 1 1.8a9 9 0 0 0 3.7 3q1.2.6 3 .5t3.5-1a8 8 0 0 0 2.9-2.7m43.3-2.4a17 17 0 0 1-5.5 6.2q-3.4 2.4-7.9 2.4-4 0-6.9-1.4t-4.9-3.8a16 16 0 0 1-2.9-5.6q-.9-3.2-.9-6.7a20 20 0 0 1 4-11.8q1.8-2.3 4.7-3.8 2.8-1.5 6.3-1.4 3.5 0 6 1.1 2.7 1.2 4.2 3 1.5 2 2.3 4.5t.7 5.4v2.2H726q0 3.3.6 5.9a14 14 0 0 0 2 4.6q1.3 1.9 3.3 3 2 1 5 1.1 3 0 5-1.4 2.3-1.3 4.2-5zm-7.3-12.5q0-1.8-.3-4-.3-2-1-3.5-.8-1.5-2.1-2.5t-3.4-1q-3.5 0-5.8 3-2.3 2.9-2.5 8zm26.2 21q-7 0-11-4.7-4-4.6-4-12.6 0-3.4 1-6.4 1.1-3 3.1-5.5a15 15 0 0 1 11.4-5.2q4.8 0 7.8 2.3t3 6.3q0 1.5-.8 2.9t-2.6 1.3q-2 0-3-1a3 3 0 0 1-1.1-2.2q0-1.5.4-3.1l.4-2.3a3 3 0 0 0-1.7-1.4q-1.2-.3-2.6-.3t-3 .6q-1.5.7-2.8 2.5-1.2 1.7-2 4.5a26 26 0 0 0-.8 6.8q0 6 2.8 10a8 8 0 0 0 7.2 3.9 9 9 0 0 0 5.3-1.6q2.2-1.5 4-4.6l2.2 1.4a17 17 0 0 1-5.8 6.2 14 14 0 0 1-7.4 2.2m31.6-.8h-15.8v-2.2l3-.4q.9-.3 1.4-1 .4-.8.4-2V105a4 4 0 0 0-.5-1.9q-.4-.8-1.3-1.5l-1.8-.7-2.2-.3v-2.2l11.5-.7.5.5v26.6q0 1.2.4 2 .5.7 1.4 1a11 11 0 0 0 3 .8zm-4.2-46q0 2-1.2 3.3a4 4 0 0 1-6 0q-1.2-1.2-1.2-3t1.2-3.2 3-1.3a4 4 0 0 1 3 1.3q1.2 1.2 1.2 3m39.2 45.4-2.7.9q-1.2.4-2.7.4-2.6 0-4.1-1.3-1.5-1.2-2-3.5h-.2q-2.1 2.4-4.6 3.7a13 13 0 0 1-6 1.2q-3.7 0-6-2.2a8 8 0 0 1-2.4-6q0-1.8.5-3.3a8 8 0 0 1 3.8-4.5l2.6-1.2 6-2.1q4.4-1.5 6.2-2.4v-3.3l-.2-1.6a7 7 0 0 0-2.7-4.5q-1.2-.9-3.4-.9-1.6 0-2.8.5-1.4.6-1.9 1l.3 2 .3 2.4q0 1.2-1 2.2t-2.9 1q-1.7 0-2.4-1.3a5 5 0 0 1 .3-5.5q1-1.5 2.8-2.5a15 15 0 0 1 7.7-2.2q2.8 0 4.9.4A9 9 0 0 1 825 99q1.8 1.3 2.6 3.3t.9 5.5a315 315 0 0 1-.2 16.4q0 1.2.4 2t1.4 1.3q.5.3 1.6.3h2.2zm-11.6-17.5q-2.8.7-5 1.6a20 20 0 0 0-3.9 2 9 9 0 0 0-2.6 2.7q-1 1.5-1 3.6 0 2.8 1.5 4 1.5 1.5 3.7 1.4 2.4 0 4.1-1.2a12 12 0 0 0 3-2.7zm30.1 18h-15.9v-2.1l3-.4q1-.3 1.4-1 .5-.8.5-2V87.3a5 5 0 0 0-.5-2.3q-.5-1-1.3-1.6-.6-.4-2.2-.7-1.7-.4-2.6-.4V80l12.3-.7.5.5v44.8q0 1.2.4 2 .5.6 1.4 1a8 8 0 0 0 3 .8zm42.1 1.2a20 20 0 0 1-15-6.4q-2.8-3.2-4.6-7.7t-1.8-10q0-5.7 1.8-10.3a24 24 0 0 1 4.7-8 21 21 0 0 1 16-6.8 22 22 0 0 1 11.6 3.3l1.4-2.2h2.6l.3 16.7h-2.7q-.6-2.4-1.6-5.3t-2.5-4.8a12 12 0 0 0-3.8-3.6 10 10 0 0 0-5-1.3 13 13 0 0 0-10.7 5.7q-2 2.6-3 6.8a36 36 0 0 0 0 17.5q1.1 3.8 3.3 6.6 2 3 5 4.4 2.9 1.6 6.5 1.6a14 14 0 0 0 8.8-3 17 17 0 0 0 5-7.4l2.5 1.2q-3 7-7.6 10-4.7 3-11.2 3m53.9-17.8q0 3.5-1.1 6.8t-3.1 5.6q-2.4 2.7-5.3 4a17 17 0 0 1-12.7.1 15 15 0 0 1-5-3.4 16 16 0 0 1-3.5-5.4q-1.2-3.3-1.3-7.2 0-7.7 4.5-12.5a15 15 0 0 1 11.7-5 15 15 0 0 1 11.3 4.7q4.5 4.6 4.5 12.3m-6.9 0q0-2.4-.5-5.2-.4-2.7-1.5-4.7a9 9 0 0 0-2.8-3.3 7 7 0 0 0-4.2-1.2q-2.5 0-4.3 1.3t-3 3.4q-1 2-1.5 4.6a31 31 0 0 0 .1 10.9 17 17 0 0 0 1.7 4.8 9 9 0 0 0 2.8 3.4q1.7 1.2 4.2 1.2 4.2 0 6.6-4t2.4-11.1m27 16.7h-16v-2.2l3-.4q1-.3 1.4-1 .5-.8.5-2v-38a5 5 0 0 0-.5-2.3q-.5-1-1.4-1.6-.6-.4-2.2-.7-1.5-.4-2.5-.4V80l12.3-.7.4.5v44.8q0 1.2.5 2 .4.6 1.4 1a8 8 0 0 0 3 .8zm19.3 0H972v-2.2l3-.4q1-.3 1.4-1 .5-.8.5-2v-38a5 5 0 0 0-.5-2.3q-.5-1-1.4-1.6-.5-.4-2.1-.7-1.7-.4-2.6-.4V80l12.3-.7.5.5v44.8q0 1.2.4 2 .5.6 1.4 1a8 8 0 0 0 3 .8zm33.2-7.7a17 17 0 0 1-5.5 6.2q-3.5 2.4-8 2.4-4 0-6.8-1.4-3-1.4-5-3.8a16 16 0 0 1-2.8-5.6q-1-3.2-1-6.7a20 20 0 0 1 4-11.8q2-2.3 4.7-3.8t6.3-1.4 6.1 1.1q2.6 1.2 4.2 3 1.5 2 2.2 4.5t.8 5.4v2.2h-21.7q0 3.3.7 5.9a14 14 0 0 0 1.9 4.6q1.3 1.9 3.4 3 2 1 5 1.1 3 0 5-1.4 2.2-1.3 4.2-5zm-7.3-12.5q0-1.8-.4-4-.3-2-1-3.5-.8-1.5-2-2.5-1.4-1-3.5-1-3.4 0-5.8 3-2.2 2.9-2.5 8zm26.2 21q-7.2 0-11.1-4.7-4-4.6-4-12.6 0-3.4 1-6.4 1.2-3 3.2-5.5a15 15 0 0 1 11.3-5.2q4.8 0 7.8 2.3t3 6.3q0 1.5-.7 2.9-.9 1.3-2.7 1.3-2 0-3-1a3 3 0 0 1-1-2.2q0-1.5.3-3.1l.5-2.3a3 3 0 0 0-1.8-1.4q-1.2-.3-2.5-.3-1.5 0-3 .6t-2.9 2.5q-1.2 1.7-2 4.5a26 26 0 0 0-.7 6.8q0 6 2.7 10a8 8 0 0 0 7.2 3.9 9 9 0 0 0 5.4-1.6q2.2-1.5 4-4.6l2.1 1.4a17 17 0 0 1-5.7 6.2 14 14 0 0 1-7.4 2.3m35.9-2.2-4.1 1.5q-2 .6-4.7.6-4.1 0-5.8-2a9 9 0 0 1-1.7-6v-22h-5.9V98h6V88h6.1v10h9.4v3.2h-9.3v18.3l.1 3.4q.1 1.4.7 2.4t1.6 1.5 2.9.5l4.7-.6zm19.1 1.4h-15.8v-2.2l3-.4q.9-.3 1.3-1 .5-.8.5-2V105a4 4 0 0 0-.5-1.9q-.5-.8-1.3-1.5-.6-.4-1.9-.7l-2.1-.3v-2.2l11.5-.7.5.5v26.6q0 1.2.4 2 .5.7 1.4 1a11 11 0 0 0 3 .8zm-4.2-46q0 2-1.2 3.3a4 4 0 0 1-6 0q-1.2-1.2-1.3-3 0-1.8 1.3-3.2 1.2-1.3 3-1.3a4 4 0 0 1 3 1.3q1.2 1.2 1.2 3m40 29.3q0 3.5-1 6.8-1.2 3.3-3.1 5.6-2.3 2.7-5.4 4a17 17 0 0 1-12.6.1 15 15 0 0 1-5-3.4 16 16 0 0 1-3.5-5.4q-1.2-3.3-1.3-7.2 0-7.7 4.5-12.5a15 15 0 0 1 11.7-5 15 15 0 0 1 11.3 4.7q4.5 4.6 4.5 12.3m-6.8 0q0-2.4-.5-5.2-.5-2.7-1.5-4.7a9 9 0 0 0-2.8-3.3 7 7 0 0 0-4.2-1.2q-2.5 0-4.3 1.3t-3 3.4q-1 2-1.5 4.6a31 31 0 0 0 .1 10.9 17 17 0 0 0 1.7 4.8 9 9 0 0 0 2.8 3.4q1.7 1.2 4.2 1.2 4.2 0 6.6-4t2.4-11.1m47.7 16.7h-16V129l3.2-.4q.9-.3 1.3-1 .5-.8.5-2v-16.8a8 8 0 0 0-1.7-5.4 5 5 0 0 0-4-1.8 9 9 0 0 0-3.2.5q-1.5.6-2.5 1.3-1.2.9-1.8 1.7l-1 1.4v18.8q0 1.1.5 1.8.5.8 1.4 1.2l1.5.5 1.7.2v2.2h-16V129l3-.4q.8-.3 1.4-1 .4-.8.4-2V105q0-1-.5-2t-1.3-1.6l-1.5-.6-1.9-.2v-2.2l10.9-.7.5.5v4.6h.1l4.3-3.7a12 12 0 0 1 6.7-1.9q4.7 0 7 3t2.3 7.8v17q-.1 1.1.4 1.8.3.8 1.3 1.1a9 9 0 0 0 3 .7zm25.6-16q1.4 1.2 2 2.7a9 9 0 0 1 .8 3.8q0 4.5-3.4 7.5-3.4 2.9-8.8 2.9-2.8 0-5.2-1-2.5-1.2-3.5-2l-.6 2.2h-2.5l-.4-11.4h2.3q.3 1.4 1.2 3t2 3.2q1.4 1.4 3.1 2.4t4.1 1q3.2 0 5-1.4a5 5 0 0 0 1.6-4.2 5 5 0 0 0-.5-2.4q-.7-1-1.6-1.7-1.1-.8-2.7-1.4l-3.6-1.2-3.4-1.3q-2-.8-3.3-2-1.5-1-2.4-2.8-.9-1.5-.9-4 0-4 3-6.7t8-2.8a16 16 0 0 1 7.2 1.7l.7-1.7h2.4l.5 10.5h-2.3q-.6-3.6-3-5.8a8 8 0 0 0-5.6-2.2q-2.7 0-4.3 1.4t-1.5 3.3q0 1.5.5 2.5t1.5 1.7l2.5 1.2 3.8 1.3q2.2.7 4 1.6 2 1 3.3 2" data-text="Archives &amp; Special Collections"/>
              </a>
            </svg>
          </li>
        </ul>
        <ul>
          <li><a href="{{ archivesspace_public_url }}">Collection Guides</a></li>
        </ul>
      </nav>
    </header>
    <main class="container">
      <hgroup>
        {% if collection %}
        <nav aria-label="breadcrumb">
          <ul>
            <li><a href="{{ archivesspace_public_url | trim('/') }}{{ collection_uri }}">{{ collection }}</a></li>
            {% if series %}
            <li><a href="{{ archivesspace_public_url | trim('/') }}{{ series_uri }}">{{ series }}</a></li>
            {% endif %}
            {% if subseries %}
            <li><a href="{{ archivesspace_public_url | trim('/') }}{{ subseries_uri }}">{{ subseries }}</a></li>
            {% endif %}
            {% if file %}
            <li><a href="{{ archivesspace_public_url | trim('/') }}{{ file_uri }}">{{ file }}</a></li>
            {% endif %}
            <li>
              <a href="{{ archivesspace_public_url | trim('/') }}{{ archival_object_uri }}" title="open the {{ title | e }} collection guide metadata record">
                <span class="svg-underline">
                  <svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
                    <!-- Font Awesome Free 6.4.2 by @fontawesome - https://fontawesome.com License - https://fontawesome.com/license (Commercial License) Copyright 2023 Fonticons, Inc. -->
                    <path d="M432,320H400a16,16,0,0,0-16,16V448H64V128H208a16,16,0,0,0,16-16V80a16,16,0,0,0-16-16H48A48,48,0,0,0,0,112V464a48,48,0,0,0,48,48H400a48,48,0,0,0,48-48V336A16,16,0,0,0,432,320ZM488,0h-128c-21.37,0-32.05,25.91-17,41l35.73,35.73L135,320.37a24,24,0,0,0,0,34L157.67,377a24,24,0,0,0,34,0L435.28,133.32,471,169c15,15,41,4.5,41-17V24A24,24,0,0,0,488,0Z">
                  </svg>
                </span><span class="visually-hidden">open the {{ title | e }} collection guide metadata record</span>
              </a>
            </li>
          </ul>
        </nav>
        {% endif %}
        <h1>
          {{ title | e }}
        </h1>
        {% if dates %}
        <p>
          {% for date in dates %}
          <span>{{ date }}</span>{{ "; " if not loop.last else "" }}
          {% endfor %}
        </p>
        {% endif %}
      </hgroup>
      {% block viewer %}{% endblock %}
      <dl id="metadata">
        <dt>Title</dt>
        <dd>{{ title | e }}</dd>
        {% if collection %}
        <dt>Collection</dt>
        <dd><a href="{{ archivesspace_public_url | trim('/') }}{{ collection_uri }}">{{ collection }}</a></dd>
        {% endif %}
        {% if series %}
        <dt>Series</dt>
        <dd><a href="{{ archivesspace_public_url | trim('/') }}{{ series_uri }}">{{ series }}</a></dd>
        {% endif %}
        {% if subseries %}
        <dt>Sub-Series</dt>
        <dd><a href="{{ archivesspace_public_url | trim('/') }}{{ subseries_uri }}">{{ subseries }}</a></dd>
        {% endif %}
        {% if identifier %}
        <dt>Identifier</dt>
        <dd><a href="{{ archivesspace_public_url | trim('/') }}{{ archival_object_uri }}">{{ identifier }}</a></dd>
        {% endif %}
        {% if dates %}
        <dt>Dates</dt>
        {% for date in dates %}
        <dd>{{ date }}</dd>
        {% endfor %}
        {% endif %}
        {% if creators %}
        <dt>Creators</dt>
        {% for creator in creators %}
        <dd><a href="{{ archivesspace_public_url | trim('/') }}{{ creator }}">{{ creators[creator] }}</a></dd>
        {% endfor %}
        {% endif %}
        {% if extents %}
        <dt>Extents</dt>
        {% for extent in extents %}
        <dd>{{ extent }}</dd>
        {% endfor %}
        {% endif %}
        {% if subjects %}
        <dt>Subjects</dt>
        {% for subject in subjects %}
        <dd><a href="{{ archivesspace_public_url | trim('/') }}{{ subject }}">{{ subjects[subject] }}</a></dd>
        {% endfor %}
        {% endif %}
        {% if notes %}
        {% for note_label, note_contents in notes.items() if note_contents %}
        <dt>{{ note_label }}</dt>
        {% for note_content in note_contents %}
        <dd>{{ note_content }}</dd>
        {% endfor %}
        {% endfor %}
        {% endif %}
      </dl>
      {% block after_metadata %}{% endblock %}
    </main>
    <footer>
      <div class="container">
        <article>{{ rights }}</article>
      </div>
      <footer-global-lite
          archives
          custom
          header="Digital Collections">
        <a slot="custom-links" class="custom-links" aria-label="footer navigation" target="_blank" href="https://collections.archives.caltech.edu/">Collection Guides</a>
        <a slot="custom-links" class="custom-links" aria-label="footer navigation" target="_blank" href="https://library.caltech.edu/archives/exhibits/digital">Digital Exhibits</a>
      </footer-global-lite>
    </footer>
    {% if matomo_tracker_url %}
    <img referrerpolicy="no-referrer-when-downgrade" src="{{ matomo_tracker_url }}" style="border:0; display:none;" alt="">
    {% endif %}
    {#- usage beacon: the site’s access logs count a page view from this request #}
    <img src="/caltecharchives.gif?id={{ ark | urlencode }}" width="1" height="1" style="border:0; display:none;" alt="">
  </body>
</html>
