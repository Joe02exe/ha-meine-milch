![Meine Milch for Home Assistant, unofficial](docs/images/banner.png)

# Meine Milch for Home Assistant (unofficial)

Shows your milk deliveries and lab results in Home Assistant. For members of
the South Tyrolean dairies that use the **Meine Milch** app.

> **Status: early version.** The integration is tested against simulated
> responses only, not yet against a real account.

This is a private community project. It is not affiliated with or endorsed by
the Sennereiverband Südtirol, the dairies or KIM Keep In Mind GmbH.

## Sensors

![Example dashboard with deliveries, lab results and reference quantity](docs/images/sensors.png)

*Illustration with made-up data, not a screenshot. You arrange the cards on your
own dashboard.*

| Sensor | Unit |
| --- | --- |
| Last delivery, milk this month | L |
| Last delivery date | |
| Milk temperature | °C |
| Reference quantity, delivered against reference quantity | kg |
| Fat, protein | % |
| Urea, cell count, germ count | as shown in the app |

Lab results arrive later than deliveries, so these sensors show the newest
result available. The API does not state units. Litres, °C and % are
assumptions; please compare them with the app or your milk statement.

## Installation

[![Open this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Joe02exe&repository=ha-meine-milch&category=integration)

1. In HACS, open the menu and choose **Custom repositories**.
2. Add `https://github.com/Joe02exe/ha-meine-milch` as type **Integration**.
3. Install **Meine Milch (unofficial)** and restart Home Assistant.
4. Go to **Settings > Devices & services > Add integration** and search for
   **Meine Milch**.
5. Enter the phone number registered with your dairy, then the code you
   receive by SMS.

Without HACS, copy `custom_components/meine_milch` into the
`custom_components` folder of your Home Assistant configuration.

## Privacy

- Home Assistant talks directly to `app.milch.cloud`, the server used by the
  app. No other server is involved.
- After login, the integration only reads data. It polls every 6 hours.
- The phone number and login token are stored in your Home Assistant
  configuration, including its backups. Never post them in an issue.

## Limitations

- The API is undocumented and can change with any app update.
- History starts when you install the integration; older deliveries are not
  imported.

## Development

```sh
uv run --no-project --python 3.14 --with-requirements requirements_test.txt pytest
uvx ruff check . && uvx ruff format --check .
```

## License

[MIT](LICENSE)
