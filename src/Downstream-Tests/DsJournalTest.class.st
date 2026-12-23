Class {
	#name : 'DsJournalTest',
	#superclass : 'DsJournalingTest',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'tests' }
DsJournalTest >> testEventIsOneLineOfJson [

	| text |
	text := 'two{1}lines' format: { String lf }.
	journal event: 'loaded' with: { ('text' -> text) }.
	self assert: self events size equals: 1.
	self assert: (self events first at: 'text') equals: text
]

{ #category : 'tests' }
DsJournalTest >> testExceptionSaysItsClassTextAndStack [

	| event |
	[ self error: 'wrong' ]
		on: Error
		do: [ :e | journal event: 'stopped' with: #(  ) exception: e ].
	event := self events first.
	self assert: (event at: 'class') equals: 'Error'.
	self assert: (event at: 'text') equals: 'wrong'.
	self assert:
		((event at: 'stack') anySatisfy: [ :each | (each at: 'method') = 'DsJournalTest>>testExceptionSaysItsClassTextAndStack' ])
]

{ #category : 'tests' }
DsJournalTest >> testMessageNotUnderstoodSaysSelectorAndReceiver [

	| details |
	[ 3 perform: #noSuchMessage ]
		on: Error
		do: [ :e | journal event: 'stopped' with: #(  ) exception: e ].
	details := self events first at: 'details'.
	self assert: (details at: 'selector') equals: 'noSuchMessage'.
	self assert: (details at: 'receiver') equals: 'SmallInteger'
]

{ #category : 'tests' }
DsJournalTest >> testTextOfAnExceptionCanFail [
	"The text runs code of the project."

	| exception |
	exception := Error new.
	exception messageText: DsBadText new.
	[ exception signal ]
		on: Error
		do: [ :e | journal event: 'stopped' with: #(  ) exception: e ].
	self assert: (self events first at: 'text') equals: 'the text of the error fails with ZeroDivide'
]
