FROM quay.io/keycloak/keycloak:26.7.1 AS construccion
ENV KC_DB=postgres KC_CACHE=local KC_HEALTH_ENABLED=true
RUN /opt/keycloak/bin/kc.sh build

FROM quay.io/keycloak/keycloak:26.7.1
COPY --from=construccion /opt/keycloak/ /opt/keycloak/
COPY realm.json /opt/keycloak/data/import/agebatp-realm.json
ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
# El dominio se importa solo si todavía no existe; después se administra desde la consola.
CMD ["start", "--optimized", "--import-realm"]
