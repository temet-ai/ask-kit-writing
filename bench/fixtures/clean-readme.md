# Post Office Tracker

Post Office Tracker lists the parcels waiting at one Ankh-Morpork sorting office. It reads a CSV file of parcels and prints one line for each.

## Install

Run `npm install post-office-tracker`. It needs Node.js 22 or later.

## Usage

Run `tracker parcels.csv`. Each line holds the parcel number, the street it is going to and the days it has waited.

## Limits

It reads files of up to 10,000 parcels. Larger files stop with an error that names the line.
