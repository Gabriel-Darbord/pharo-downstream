"
I use a class that the planted change renames. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedRenamedClassTest suite run
```
"
Class {
	#name : 'PlantedRenamedClassTest',
	#superclass : 'TestCase',
	#category : 'Planted-RenamedClass',
	#package : 'Planted-RenamedClass'
}

{ #category : 'tests' }
PlantedRenamedClassTest >> testSize [

	| ledger |
	ledger := PlantedLedger new.
	ledger add: 'rent'.
	self assert: ledger size equals: 1
]
