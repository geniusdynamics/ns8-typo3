<!--
  Copyright (C) 2022 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("settings.title") }}</h2>
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getConfiguration">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-configuration')"
          :description="error.getConfiguration"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light>
          <cv-form @submit.prevent="configureModule">
            <cv-text-input
              :label="$t('settings.typo3_fqdn')"
              placeholder="typo3.example.org"
              v-model.trim="host"
              class="mg-bottom"
              :invalid-message="$t(error.host)"
              :disabled="loading.getConfiguration || loading.configureModule"
              ref="host"
            >
            </cv-text-input>
            <template v-if="!initialized && !loading.getConfiguration">
              <cv-text-input
                :label="$t('settings.admin_username')"
                v-model="adminUsername"
                ref="adminUsername"
                :invalid-message="error.adminUsername"
                type="text"
                required
                :disabled="stillLoading"
                class="mg-bottom"
              />
              <cv-text-input
                :label="$t('settings.admin_password')"
                v-model="adminPassword"
                ref="adminPassword"
                :invalid-message="error.adminPassword"
                :type="showAdminPassword ? 'text' : 'password'"
                autocomplete="new-password"
                required
                :disabled="stillLoading"
                class="mg-bottom"
              />
              <div class="mg-bottom">
                <NsButton
                  type="button"
                  kind="secondary"
                  :disabled="stillLoading"
                  @click="generateAdminPassword"
                >
                  {{ $t("settings.generate_admin_password") }}
                </NsButton>
                <NsButton
                  v-if="adminPassword"
                  type="button"
                  kind="ghost"
                  :disabled="stillLoading"
                  @click="copyAdminPassword"
                >
                  {{
                    $t(
                      copiedAdminPassword
                        ? "settings.admin_password_copied"
                        : "settings.copy_admin_password"
                    )
                  }}
                </NsButton>
                <p v-if="showAdminPassword">
                  {{ $t("settings.save_generated_password") }}
                </p>
              </div>
              <cv-text-input
                :label="$t('settings.admin_email')"
                v-model="adminEmail"
                ref="adminEmail"
                :invalid-message="error.adminEmail"
                type="email"
                required
                :disabled="stillLoading"
                class="mg-bottom"
              />
            </template>
            <NsToggle
              value="letsEncrypt"
              :label="core.$t('apps_lets_encrypt.request_https_certificate')"
              v-model="isLetsEncryptEnabled"
              :disabled="stillLoading"
              class="mg-bottom"
            >
              <template #tooltip>
                <div class="mg-bottom-sm">
                  {{ core.$t("apps_lets_encrypt.lets_encrypt_tips") }}
                </div>
                <div class="mg-bottom-sm">
                  <cv-link @click="goToCertificates">
                    {{ core.$t("apps_lets_encrypt.go_to_tls_certificates") }}
                  </cv-link>
                </div>
              </template>
              <template slot="text-left">{{
                $t("settings.disabled")
              }}</template>
              <template slot="text-right">{{
                $t("settings.enabled")
              }}</template>
            </NsToggle>
            <cv-row
              v-if="isLetsEncryptCurrentlyEnabled && !isLetsEncryptEnabled"
            >
              <cv-column>
                <NsInlineNotification
                  kind="warning"
                  :title="
                    core.$t('apps_lets_encrypt.lets_encrypt_disabled_warning')
                  "
                  :description="
                    core.$t(
                      'apps_lets_encrypt.lets_encrypt_disabled_warning_description',
                      {
                        node: this.status.node_ui_name
                          ? this.status.node_ui_name
                          : this.status.node,
                      }
                    )
                  "
                  :showCloseButton="false"
                />
              </cv-column>
            </cv-row>
            <cv-toggle
              value="httpToHttps"
              :label="$t('settings.http_to_https')"
              v-model="isHttpToHttpsEnabled"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            >
              <template slot="text-left">{{
                $t("settings.disabled")
              }}</template>
              <template slot="text-right">{{
                $t("settings.enabled")
              }}</template>
            </cv-toggle>
            <h3 class="mg-bottom">{{ $t("settings.sites") }}</h3>
            <p class="mg-bottom">{{ $t("settings.sites_help") }}</p>
            <div
              v-for="(site, index) in sites"
              :key="site.id"
              class="mg-bottom"
            >
              <NsTextInput
                v-model.trim="site.host"
                :label="$t('settings.site_hostname')"
                :disabled="stillLoading"
                required
                class="mg-bottom"
              />
              <NsCheckbox
                v-model="site.lets_encrypt"
                :label="$t('settings.site_certificate')"
                :disabled="stillLoading"
              />
              <NsButton
                type="button"
                kind="ghost"
                :icon="TrashCan20"
                :disabled="stillLoading"
                @click="sites.splice(index, 1)"
              >
                {{ $t("settings.remove_site") }}
              </NsButton>
            </div>
            <NsButton
              type="button"
              kind="secondary"
              :icon="Add20"
              :disabled="stillLoading || sites.length >= 30"
              class="mg-bottom"
              @click="addSite"
            >
              {{ $t("settings.add_site") }}
            </NsButton>
            <NsInlineNotification
              v-if="error.sites"
              kind="error"
              :title="$t('settings.sites')"
              :description="error.sites"
              :showCloseButton="false"
            />
            <h3 class="mg-bottom">{{ $t("settings.mcp_title") }}</h3>
            <NsCheckbox
              v-model="mcpEnabled"
              :label="$t('settings.mcp_enabled')"
              :disabled="stillLoading"
              class="mg-bottom"
            />
            <template v-if="mcpEnabled">
              <p class="mg-bottom">
                {{ $t("settings.mcp_help") }}
                <code v-if="host">https://{{ host }}/mcp</code>
              </p>
              <NsCheckbox
                v-model="mcpDynamicRegistration"
                :label="$t('settings.mcp_dynamic_registration')"
                :disabled="stillLoading"
                class="mg-bottom"
              />
            </template>
            <h3 class="mg-bottom">{{ $t("settings.vault_title") }}</h3>
            <cv-select
              v-model="openbaoModule"
              :label="$t('settings.vault_provider')"
              :disabled="stillLoading"
              class="mg-bottom"
            >
              <cv-select-option value="">{{
                $t("settings.vault_local")
              }}</cv-select-option>
              <cv-select-option
                v-for="provider in openbaoProviders"
                :key="provider.id"
                :value="provider.id"
                >{{ provider.label }}</cv-select-option
              >
            </cv-select>
            <p v-if="openbaoModule" class="mg-bottom">
              {{ $t("settings.openbao_help") }}
            </p>
            <p
              v-if="openbaoModule === openbaoStatusModule && openbaoStatus"
              class="mg-bottom"
            >
              {{ $t("settings.openbao_" + openbaoStatus) }}
            </p>
            <NsInlineNotification
              v-if="error.openbao_module"
              kind="error"
              :title="$t('settings.vault_title')"
              :description="error.openbao_module"
              :showCloseButton="false"
            />
            <h3 class="mg-bottom">{{ $t("settings.valkey_title") }}</h3>
            <cv-select
              v-model="valkeyModule"
              :label="$t('settings.valkey_provider')"
              :disabled="stillLoading"
              class="mg-bottom"
            >
              <cv-select-option value="">{{
                $t("settings.valkey_default")
              }}</cv-select-option>
              <cv-select-option
                v-for="provider in valkeyProviders"
                :key="provider.id"
                :value="provider.id"
                >{{ provider.label }} ({{ provider.mode }})</cv-select-option
              >
            </cv-select>
            <NsInlineNotification
              v-if="error.valkey_module"
              kind="error"
              :title="$t('settings.valkey_title')"
              :description="error.valkey_module"
              :showCloseButton="false"
            />
            <h3 class="mg-bottom">{{ $t("settings.dns_title") }}</h3>
            <p class="mg-bottom">{{ $t("settings.dns_help") }}</p>
            <NsTextInput
              v-model.trim="dnsIPv4"
              :label="$t('settings.dns_ipv4')"
              :disabled="stillLoading"
              class="mg-bottom"
            />
            <NsTextInput
              v-model.trim="dnsIPv6"
              :label="$t('settings.dns_ipv6')"
              :disabled="stillLoading"
              class="mg-bottom"
            />
            <NsInlineNotification
              v-if="error.dns_addresses"
              kind="error"
              :title="$t('settings.dns_title')"
              :description="error.dns_addresses"
              :showCloseButton="false"
            />
            <ul v-if="Object.keys(dnsStatus).length" class="mg-bottom">
              <li v-for="(status, hostname) in dnsStatus" :key="hostname">
                {{ hostname }} · {{ $t("settings." + status) }}
              </li>
            </ul>
            <h3 class="mg-bottom">{{ $t("settings.sign_in") }}</h3>
            <cv-select
              v-model="ldapDomain"
              :label="$t('settings.ldap_domain')"
              :disabled="stillLoading"
              class="mg-bottom"
            >
              <cv-select-option value="">{{
                $t("settings.disabled")
              }}</cv-select-option>
              <cv-select-option
                v-for="domain in ldapDomains"
                :key="domain"
                :value="domain"
                >{{ domain }}</cv-select-option
              >
            </cv-select>
            <NsTextInput
              v-if="ldapDomain"
              v-model.trim="ldapUsers"
              :label="$t('settings.ldap_users')"
              :helper-text="$t('settings.ldap_users_help')"
              :disabled="stillLoading"
              required
              class="mg-bottom"
            />
            <cv-select
              v-model="oidcProvider"
              :label="$t('settings.oidc_provider')"
              :disabled="stillLoading"
              class="mg-bottom"
              @change="oidcDomain = ''"
            >
              <cv-select-option value="">{{
                $t("settings.disabled")
              }}</cv-select-option>
              <cv-select-option
                v-for="provider in oidcProviders"
                :key="provider.id"
                :value="provider.id"
                >{{ provider.label }}</cv-select-option
              >
            </cv-select>
            <cv-select
              v-if="oidcProvider"
              v-model="oidcDomain"
              :label="$t('settings.oidc_domain')"
              :disabled="stillLoading"
              class="mg-bottom"
            >
              <cv-select-option value="">{{
                $t("settings.oidc_choose_domain")
              }}</cv-select-option>
              <cv-select-option
                v-for="domain in oidcDomains"
                :key="domain"
                :value="domain"
                >{{ domain }}</cv-select-option
              >
            </cv-select>
            <NsInlineNotification
              v-if="error.auth"
              kind="error"
              :title="$t('settings.sign_in')"
              :description="error.auth"
              :showCloseButton="false"
            />
            <!-- advanced options -->
            <cv-accordion ref="accordion" class="maxwidth mg-bottom">
              <cv-accordion-item :open="toggleAccordion[0]">
                <template slot="title">{{ $t("settings.advanced") }}</template>
                <template slot="content"> </template>
              </cv-accordion-item>
            </cv-accordion>
            <cv-row v-if="error.configureModule">
              <cv-column>
                <NsInlineNotification
                  kind="error"
                  :title="$t('action.configure-module')"
                  :description="error.configureModule"
                  :showCloseButton="false"
                />
              </cv-column>
            </cv-row>
            <cv-row v-if="error.getStatus">
              <cv-column>
                <NsInlineNotification
                  kind="error"
                  :title="$t('action.get-status')"
                  :description="error.getStatus"
                  :showCloseButton="false"
                />
              </cv-column>
            </cv-row>
            <cv-row v-if="validationErrorDetails.length">
              <cv-column>
                <NsInlineNotification
                  kind="error"
                  :title="
                    core.$t('apps_lets_encrypt.cannot_obtain_certificate')
                  "
                  :showCloseButton="false"
                >
                  <template #description>
                    <div class="flex flex-col gap-2">
                      <div
                        v-for="(detail, index) in validationErrorDetails"
                        :key="index"
                      >
                        {{ detail }}
                      </div>
                    </div>
                  </template>
                </NsInlineNotification>
              </cv-column>
            </cv-row>
            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="loading.configureModule"
              :disabled="loading.getConfiguration || loading.configureModule"
              >{{ $t("settings.save") }}</NsButton
            >
          </cv-form>
        </cv-tile>
      </cv-column>
    </cv-row>
    <cv-row v-if="initialized" class="extensions">
      <cv-column>
        <ExtensionInstaller
          :installed="extensions"
          :disabled="stillLoading"
          @installed="getConfiguration"
        />
      </cv-column>
    </cv-row>
  </cv-grid>
</template>

<script>
import to from "await-to-js";
import ExtensionInstaller from "../components/ExtensionInstaller.vue";
import { mapState } from "vuex";
import {
  QueryParamService,
  UtilService,
  TaskService,
  IconService,
  PageTitleService,
} from "@nethserver/ns8-ui-lib";

export default {
  name: "Settings",
  components: { ExtensionInstaller },
  mixins: [
    TaskService,
    IconService,
    UtilService,
    QueryParamService,
    PageTitleService,
  ],
  pageTitle() {
    return this.$t("settings.title") + " - " + this.appName;
  },
  data() {
    return {
      q: {
        page: "settings",
      },
      status: {},
      validationErrorDetails: [],
      urlCheckInterval: null,
      host: "",
      sites: [],
      initialized: false,
      adminUsername: "admin",
      showAdminPassword: false,
      copiedAdminPassword: false,
      mcpEnabled: false,
      mcpDynamicRegistration: false,
      openbaoModule: "",
      openbaoStatusModule: "",
      openbaoStatus: "",
      openbaoProviders: [],
      valkeyModule: "",
      valkeyProviders: [],
      dnsIPv4: "",
      dnsIPv6: "",
      dnsStatus: {},
      ldapDomain: "",
      ldapUsers: "",
      ldapDomains: [],
      oidcProvider: "",
      oidcDomain: "",
      oidcProviders: [],
      extensions: [],
      adminPassword: "",
      adminEmail: "",
      isLetsEncryptEnabled: false,
      isLetsEncryptCurrentlyEnabled: false,
      isHttpToHttpsEnabled: true,
      loading: {
        getConfiguration: false,
        configureModule: false,
        getStatus: false,
      },
      error: {
        getConfiguration: "",
        configureModule: "",
        host: "",
        sites: "",
        adminUsername: "",
        adminPassword: "",
        adminEmail: "",
        auth: "",
        dns_addresses: "",
        valkey_module: "",
        openbao_module: "",
        lets_encrypt: "",
        http2https: "",
        getStatus: false,
      },
    };
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
    oidcDomains() {
      const provider = this.oidcProviders.find(
        (item) => item.id === this.oidcProvider
      );
      return provider ? provider.domains : [];
    },
    stillLoading() {
      return (
        this.loading.getConfiguration ||
        this.loading.configureModule ||
        this.loading.getStatus
      );
    },
  },
  created() {
    this.getConfiguration();
    this.getStatus();
  },
  beforeRouteEnter(to, from, next) {
    next((vm) => {
      vm.watchQueryData(vm);
      vm.urlCheckInterval = vm.initUrlBindingForApp(vm, vm.q.page);
    });
  },
  beforeRouteLeave(to, from, next) {
    clearInterval(this.urlCheckInterval);
    next();
  },
  methods: {
    generateAdminPassword() {
      const bytes = window.crypto.getRandomValues(new Uint8Array(24));
      const alphabet =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
      this.adminPassword =
        "Aa1!" + Array.from(bytes, (byte) => alphabet[byte & 63]).join("");
      this.copiedAdminPassword = false;
      this.showAdminPassword = true;
    },
    async copyAdminPassword() {
      try {
        await navigator.clipboard.writeText(this.adminPassword);
        this.copiedAdminPassword = true;
      } catch {
        this.showAdminPassword = true;
      }
    },
    addSite() {
      this.sites.push({ id: this.getUuid(), host: "", lets_encrypt: false });
    },
    goToCertificates() {
      this.core.$router.push("/settings/tls-certificates");
    },
    async getStatus() {
      this.loading.getStatus = true;
      this.error.getStatus = "";
      const taskAction = "get-status";
      const eventId = this.getUuid();
      // register to task error
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getStatusAborted
      );
      // register to task completion
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getStatusCompleted
      );
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getStatus = this.getErrorMessage(err);
        this.loading.getStatus = false;
        return;
      }
    },
    getStatusAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getStatus = this.$t("error.generic_error");
      this.loading.getStatus = false;
    },
    getStatusCompleted(taskContext, taskResult) {
      this.status = taskResult.output;
      this.loading.getStatus = false;
    },
    async getConfiguration() {
      this.loading.getConfiguration = true;
      this.error.getConfiguration = "";
      const taskAction = "get-configuration";
      const eventId = this.getUuid();

      // register to task error
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getConfigurationAborted
      );

      // register to task completion
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getConfigurationCompleted
      );

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];

      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getConfiguration = this.getErrorMessage(err);
        this.loading.getConfiguration = false;
        return;
      }
    },
    getConfigurationAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getConfiguration = this.$t("error.generic_error");
      this.loading.getConfiguration = false;
    },
    getConfigurationCompleted(taskContext, taskResult) {
      const config = taskResult.output;
      this.host = config.host;
      this.sites = (config.sites || []).map((site) => ({
        ...site,
        id: this.getUuid(),
      }));
      this.initialized = config.initialized;
      this.mcpEnabled = Boolean(config.mcp_enabled);
      this.mcpDynamicRegistration = Boolean(config.mcp_dynamic_registration);
      const openbao = config.openbao || {};
      this.openbaoModule = openbao.module || "";
      this.openbaoStatusModule = this.openbaoModule;
      this.openbaoStatus = openbao.status || "";
      this.openbaoProviders = config.openbao_providers || [];
      this.valkeyModule = config.valkey_module || "";
      this.valkeyProviders = config.valkey_providers || [];
      const dns = config.dns_addresses || {};
      this.dnsIPv4 = dns.ipv4 || "";
      this.dnsIPv6 = dns.ipv6 || "";
      this.dnsStatus = config.dns_status || {};
      const auth = config.auth || {};
      this.ldapDomain = auth.ldap_domain || "";
      this.ldapUsers = (auth.ldap_users || []).join(", ");
      this.oidcProvider = auth.oidc_provider || "";
      this.oidcDomain = auth.oidc_domain || "";
      this.ldapDomains = config.ldap_domains || [];
      this.oidcProviders = config.oidc_providers || [];
      this.extensions = config.extensions || [];
      this.isLetsEncryptEnabled = config.lets_encrypt;
      this.isLetsEncryptCurrentlyEnabled = config.lets_encrypt;
      this.isHttpToHttpsEnabled = config.http2https;

      this.loading.getConfiguration = false;
      this.focusElement("host");
    },
    validateConfigureModule() {
      this.clearErrors(this);
      this.validationErrorDetails = [];

      let isValidationOk = true;
      if (!this.host) {
        this.error.host = "common.required";

        if (isValidationOk) {
          this.focusElement("host");
        }
        isValidationOk = false;
      }
      return isValidationOk;
    },
    configureModuleValidationFailed(validationErrors) {
      this.loading.configureModule = false;
      let focusAlreadySet = false;
      for (const validationError of validationErrors) {
        const param = validationError.parameter;
        if (param === "sites") {
          this.error.sites = this.$t("settings." + validationError.error, {
            host: validationError.value,
          });
        } else if (
          ["auth", "dns_addresses", "valkey_module", "openbao_module"].includes(
            param
          )
        ) {
          this.error[param] = this.$t("settings." + validationError.error);
        } else if (validationError.details) {
          // show inline error notification with details
          this.validationErrorDetails = validationError.details
            .split("\n")
            .filter((detail) => detail.trim() !== "");
        } else {
          // set i18n error message
          this.error[param] = this.$t("settings." + validationError.error);
          if (!focusAlreadySet) {
            this.focusElement(param);
            focusAlreadySet = true;
          }
        }
      }
    },
    async configureModule() {
      this.error.test_imap = false;
      this.error.test_smtp = false;
      const isValidationOk = this.validateConfigureModule();
      if (!isValidationOk) {
        return;
      }

      this.loading.configureModule = true;
      const taskAction = "configure-module";
      const eventId = this.getUuid();

      // register to task error
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.configureModuleAborted
      );

      // register to task validation
      this.core.$root.$once(
        `${taskAction}-validation-failed-${eventId}`,
        this.configureModuleValidationFailed
      );

      // register to task completion
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.configureModuleCompleted
      );
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: {
            host: this.host,
            mcp_enabled: this.mcpEnabled,
            mcp_dynamic_registration:
              this.mcpEnabled && this.mcpDynamicRegistration,
            openbao_module: this.openbaoModule,
            valkey_module: this.valkeyModule,
            dns_addresses: { ipv4: this.dnsIPv4, ipv6: this.dnsIPv6 },
            auth: {
              ldap_domain: this.ldapDomain,
              ldap_users: this.ldapDomain
                ? [
                    ...new Set(
                      this.ldapUsers
                        .split(",")
                        .map((item) => item.trim())
                        .filter(Boolean)
                    ),
                  ]
                : [],
              oidc_provider: this.oidcProvider,
              oidc_domain: this.oidcProvider ? this.oidcDomain : "",
            },
            sites: this.sites.map(({ host, lets_encrypt }) => ({
              host,
              lets_encrypt,
            })),
            ...(!this.initialized && {
              adminUsername: this.adminUsername,
              adminPassword: this.adminPassword,
              adminEmail: this.adminEmail,
            }),
            lets_encrypt: this.isLetsEncryptEnabled,
            http2https: this.isHttpToHttpsEnabled,
          },
          extra: {
            title: this.$t("settings.instance_configuration", {
              instance: this.instanceName,
            }),
            description: this.$t("settings.configuring"),
            eventId,
          },
        })
      );
      const err = res[0];

      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.configureModule = this.getErrorMessage(err);
        this.loading.configureModule = false;
        return;
      }
    },
    configureModuleAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.configureModule = this.$t("error.generic_error");
      this.loading.configureModule = false;
    },
    configureModuleCompleted() {
      this.loading.configureModule = false;
      this.adminPassword = "";
      this.showAdminPassword = false;
      this.copiedAdminPassword = false;

      // reload configuration
      this.getConfiguration();
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";
.mg-bottom {
  margin-bottom: $spacing-06;
}

.extensions {
  margin-top: $spacing-06;
}

.maxwidth {
  max-width: 38rem;
}
</style>
