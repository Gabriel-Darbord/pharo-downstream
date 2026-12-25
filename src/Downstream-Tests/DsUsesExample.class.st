"
I am code to read. Nobody runs me: the tests of `DsUses`, `DsReceivers` and `DsSlots` look at what my methods use.

```smalltalk
(DsUses of: DsUsesExample >> #initialize slots: DsSlots new) uses
```
"
Class {
	#name : 'DsUsesExample',
	#superclass : 'Object',
	#instVars : [
		'things',
		'given',
		'both'
	],
	#classVars : [
		'Kept'
	],
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'examples' }
DsUsesExample >> askADictionary: aDictionary [

	(aDictionary includesKey: #zork) ifTrue: [ self zork ].
	aDictionary at: #older ifPresent: [ self older ].
	^ aDictionary at: #newer ifAbsent: [ self newer ]
]

{ #category : 'examples' }
DsUsesExample >> askFirst: anObject [

	(anObject respondsTo: #zork) ifTrue: [ anObject zork ].
	^ Smalltalk at: #Zork ifAbsent: [ nil ]
]

{ #category : 'examples' }
DsUsesExample >> expectNothing [

	^ [ self zork ] on: MessageNotUnderstood do: [ nil ]
]

{ #category : 'examples' }
DsUsesExample >> forAVersionMadeOfItself [

	| version |
	version := version + SystemVersion current major.
	version < 12 ifTrue: [ ^ self older ].
	^ self newer
]

{ #category : 'examples' }
DsUsesExample >> forAVersionOfSomethingElse: aRequest [

	aRequest version = 2 ifTrue: [ ^ self newer ].
	^ self older
]

{ #category : 'examples' }
DsUsesExample >> forAVersionThatIsGiven: aNumber [

	SystemVersion current major >= aNumber ifTrue: [ ^ self newer ].
	^ self older
]

{ #category : 'examples' }
DsUsesExample >> forNoVersionAfter [

	SystemVersion current major > 11 ifTrue: [ ^ self newer ].
	^ self older
]

{ #category : 'examples' }
DsUsesExample >> forOneVersion [

	SystemVersion current major < 12 ifTrue: [ self older ] ifFalse: [ self newer ].
	SystemVersion current major < 12 ifTrue: [ ^ self older ].
	^ self newer
]

{ #category : 'examples' }
DsUsesExample >> forOneVersionInAVariable [

	| version isOld |
	version := SystemVersion current major.
	isOld := version < 12.
	isOld ifTrue: [ self older ].
	version < 12 ifTrue: [ ^ self older ].
	^ self newer
]

{ #category : 'examples' }
DsUsesExample >> forget [

	given := nil.
	both := 'one'
]

{ #category : 'examples' }
DsUsesExample >> given: aContext [

	given := aContext.
	both := 1
]

{ #category : 'initialization' }
DsUsesExample >> initialize [

	super initialize.
	things := Bag new
]

{ #category : 'examples' }
DsUsesExample >> nameThings [

	(Smalltalk at: #Zork) new.
	OrderedCollection new.
	^ Kept
]

{ #category : 'examples' }
DsUsesExample >> sendToKnown [

	| local |
	local := OrderedCollection new.
	local add: 3.
	self size.
	OrderedCollection name.
	'text' asSymbol.
	things add: 4
]

{ #category : 'examples' }
DsUsesExample >> sendToUnknown: aContext [

	aContext sender.
	aContext tempNames do: [ :each | each size ].
	given tempNames.
	both printString
]

{ #category : 'examples' }
DsUsesExample >> sendWithSymbols [

	<script: #forget>
	self perform: #forget.
	#( 1 2 ) collect: #squared.
	^ #sortBlock
]
