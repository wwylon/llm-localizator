<template>
  <nav>
    <a href="/">{{ $t("nav.home") }}</a>
    <a href="/pricing">{{ $t("nav.pricing") }}</a>
  </nav>
  <p>Your subscription renews automatically every month.</p>
</template>

<script setup>
import { useI18n } from "vue-i18n";
const { t } = useI18n();
</script>
