"
I change the planted library, as a change to Pharo changes Pharo. Every part of the change breaks one planted project, or must break none. `evaluation/planted.json` says what the tool must find.

```smalltalk
PlantedChange new apply
```
"
Class {
	#name : 'PlantedChange',
	#superclass : 'Object',
	#category : 'Planted-Change',
	#package : 'Planted-Change'
}

{ #category : 'private' }
PlantedChange >> addSummary [

	PlantedDocument
		compile: 'summary ^ self title' classified: 'accessing';
		compile: 'printed ^ ''Document: '' , self summary' classified: 'printing'
]

{ #category : 'applying' }
PlantedChange >> apply [

	self
		removeMethods;
		renameClass;
		addSummary;
		changeAnswers;
		plantLoops;
		plantCrash;
		changeArchive;
		rewriteArchive;
		removeClasses
]

{ #category : 'private' }
PlantedChange >> changeAnswers [

	PlantedRate compile: 'percent ^ 25' classified: 'accessing'.
	PlantedMeasure compile: 'currency ^ ''dollar''' classified: 'accessing'
]

{ #category : 'private - archive' }
PlantedChange >> changeArchive [
	"No test of a planted project shows this part. The code of `Planted-Uses` has one use of each thing that goes, and `Planted-SilentUses` has code that only looks like one.
	The names are strings: a symbol here would count as code that still sends the message."

	#( 'oldest' 'newest' 'dusty' 'carry:to:' 'hooks' 'archiveHeader' 'closeArchive' 'shelfLimit' 'youngest' ) do: [ :each |
		PlantedArchive removeSelector: each asSymbol ].
	TPlantedNamed removeSelector: 'nickname' asSymbol.
	PlantedArchive class compile: 'shelfLimit ^ 20' classified: 'accessing'.
	PlantedStore compile: 'youngest ^ ''the youngest''' classified: 'accessing'.
	PlantedArchive
		compile: 'lockArchive ^ ''nobody can read '' , self printString , '' from now on''' classified: 'initialization';
		compile:
			'biggest self deprecated: ''Use #youngest'' transformWith: ''`@archive biggest'' -> ''`@archive youngest''. ^ ''the biggest'''
		classified: 'accessing';
		compile: 'pages ^ 12' classified: 'accessing';
		compile: 'prepareArchive ^ self' classified: 'initialization'.
	PlantedVault compile: 'keep: anArchive ^ anArchive prepareArchive; printed' classified: 'adding'
]

{ #category : 'private' }
PlantedChange >> plantCrash [

	PlantedMemory compile: 'read ^ (ExternalAddress fromAddress: 16) integerAt: 1 size: 4 signed: false' classified: 'accessing'
]

{ #category : 'private' }
PlantedChange >> plantLoops [

	PlantedCounter compile: 'next ^ count' classified: 'accessing'.
	PlantedLock compile: 'acquire [ [ true ] whileTrue ] valueUnpreemptively' classified: 'accessing'
]

{ #category : 'private - archive' }
PlantedChange >> removeClasses [

	#( #PlantedRegister #PlantedUnits #TPlantedSorted ) do: [ :each | (Smalltalk classOrTraitNamed: each) removeFromSystem ].
	Smalltalk globals removeKey: #PlantedDefaultArchive.
	PlantedArchive
		removeClassVarNamed: #Limit;
		removeSlot: (PlantedArchive slotNamed: #folder);
		removeSlot: (PlantedArchive slotNamed: #place).
	PlantedStore addSlot: #place asSlot
]

{ #category : 'private' }
PlantedChange >> removeMethods [

	PlantedAccount removeSelector: #total.
	PlantedSetup class removeSelector: #prepare.
	PlantedLogger removeSelector: #flush
]

{ #category : 'private' }
PlantedChange >> renameClass [

	PlantedLedger rename: #PlantedBook
]

{ #category : 'private - archive' }
PlantedChange >> rewriteArchive [

	PlantedArchive
		compile: 'printed ^ ''An archive '' , self archiveFooter' classified: 'printing';
		compile:
			'exportOn: aStream (PlantedShelf new oldest substrings: '' '') do: [ :word | aStream << word ] separatedBy: [ aStream tab ]'
		classified: 'printing'
]
